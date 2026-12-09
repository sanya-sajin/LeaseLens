"""LeaseLens: a background check for a Boston apartment.

Run:  streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from leaselens.address import parse_address  # noqa: E402
from leaselens.db import connect, db_path, is_sample  # noqa: E402
from leaselens.search import find_candidates  # noqa: E402
from leaselens.tour_questions import tour_questions  # noqa: E402

DBT_VARS = yaml.safe_load((ROOT / "transform" / "dbt_project.yml").read_text())["vars"]
CATEGORIES = {c["category"]: c["label"] for c in DBT_VARS["categories"]}
RECENT_YEARS = DBT_VARS["recent_years"]

st.set_page_config(page_title="LeaseLens", page_icon="🏠", layout="wide")


# ------------------------------------------------------------------ data
@st.cache_resource
def get_con():
    return connect()


def q(sql: str, params: list | None = None) -> pd.DataFrame:
    return get_con().execute(sql, params or []).df()


def one(sql: str, params: list | None = None) -> dict | None:
    df = q(sql, params)
    return None if df.empty else df.iloc[0].to_dict()


def pct_text(p, issues: float | None = None) -> str:
    """0..1 percentile (1 = most issues) -> short human label."""
    if p is None or pd.isna(p):
        return "n/a"
    if issues == 0:
        return "No issues on record"
    if p >= 0.5:
        return f"Worst {max(1, round((1 - p) * 100))}%"
    return f"Best {max(1, round(p * 100))}%"


# ------------------------------------------------------------------ sidebar
path = db_path()
with st.sidebar:
    st.title("🏠 LeaseLens")
    st.caption("What Boston's public records say about an apartment before you sign the lease.")
    if is_sample(path):
        st.warning("**Sample mode:** fake data for development. Run the real pipeline for actual results.")
    st.subheader("Data freshness")
    fresh = q("select * from mart_data_freshness")
    for _, r in fresh.iterrows():
        latest = r["latest"].strftime("%b %Y") if pd.notna(r["latest"]) else "n/a"
        st.markdown(f"**{r['source']}**: {r['records']:,} records through {latest} "
                    f"· {r['matched_share']:.0%} matched to a building")
    st.caption(f"'Recent' means the last {RECENT_YEARS} years.")
    with st.expander("What this can't tell you"):
        st.markdown(
            "- **No record ≠ no problem.** Many issues are never reported to the city.\n"
            "- A closed violation may or may not mean the problem is fixed.\n"
            "- Owners are as of the last assessment (Jan 1), so recent sales may not show.\n"
            "- Owner networks are *inferred* from shared mailing addresses and names. "
            "Treat them as leads, not facts."
        )

if "shortlist" not in st.session_state:
    st.session_state.shortlist = []

tab_check, tab_landlord, tab_compare = st.tabs(["🔎 Check an address", "🏢 Look up a landlord", "⚖️ Compare shortlist"])


# ------------------------------------------------------------------ report
def show_report(lot_id: str, unit_pid: str | None) -> None:
    lot = one("select * from mart_lots where lot_id = ?", [lot_id])
    if lot is None:
        st.error("No record for that building.")
        return
    landlord = None
    if lot.get("network_id"):
        landlord = one("select * from mart_owner_networks where network_id = ?", [lot["network_id"]])
    unit = one("select * from mart_parcels where pid = ?", [unit_pid]) if unit_pid else None
    if unit and unit.get("network_id"):
        landlord = one("select * from mart_owner_networks where network_id = ?", [unit["network_id"]])

    st.header(lot["address"])
    facts = [lot.get("neighborhood"), f"built {lot['year_built']}" if lot.get("year_built") else None,
             (f"{lot['res_units']} unit" + ("s" if lot["res_units"] != 1 else "")) if lot.get("res_units") else None,
             lot.get("building_type") or (lot.get("land_use_desc") or "").capitalize() or None]
    st.caption(" · ".join(str(f) for f in facts if f))

    c1, c2, c3, c4 = st.columns(4)
    peer = (lot.get("building_type") or "building").lower()
    c1.metric(f"Vs. other Boston {peer}s" if lot.get("building_type") else "Vs. similar buildings",
              pct_text(lot.get("issue_percentile"), lot["violations_recent"] + lot["requests_recent"]),
              help=f"Violations + housing 311 requests in the last {RECENT_YEARS} years, ranked against "
                   "Boston buildings of the same type (condo buildings: per unit).")
    c2.metric("Open violations", int(lot["violations_open"]))
    c3.metric(f"Housing 311 requests ({RECENT_YEARS} yrs)", int(lot["requests_recent"]))
    c4.metric("Winters with heat complaints", int(lot["winters_with_heat_complaints"]))

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Questions to ask on the tour")
        qs = tour_questions(lot, landlord, RECENT_YEARS)
        if not qs:
            st.success("Nothing on the city's record raises a flag here. Still ask the basics: "
                       "heat, pests, who handles repairs, and how fast.")
        for qq in qs:
            icon = {3: "🔴", 2: "🟠", 1: "🟡"}[qq.severity]
            st.markdown(f"{icon} **{qq.topic}:** {qq.question}  \n<small>{qq.evidence}</small>",
                        unsafe_allow_html=True)

        st.subheader("Record by year")
        ev = q("select * from mart_events where lot_id = ? order by event_at desc", [lot_id])
        if ev.empty:
            st.info("No violations or housing 311 requests on record.")
        else:
            ev["year"] = ev["event_at"].dt.year.astype("Int64").astype(str)
            ev["category"] = ev["category"].map(CATEGORIES).fillna("Other")
            st.bar_chart(ev.pivot_table(index="year", columns="category", values="record_id",
                                        aggfunc="count", fill_value=0))
            st.dataframe(ev[["event_at", "source", "category", "detail", "status"]],
                         hide_index=True, width="stretch")

    with right:
        st.subheader("Who owns it")
        if unit:
            st.markdown(f"**Unit {unit['unit']}:** {unit['owner_name']}"
                        + (" (owner lives there)" if unit["owner_occupied"] else ""))
        elif lot["is_condo"]:
            st.markdown(f"Condo building with {lot['n_condo_units']} separately owned units. "
                        "Enter the unit number to see who owns yours.")
            if lot.get("top_network_unit_share") and lot["top_network_unit_share"] >= 0.3:
                st.markdown(f"One owner group holds **{lot['top_network_unit_share']:.0%}** of the units.")
        else:
            st.markdown(f"**{lot['owner_name']}**" + (" (owner lives there)" if lot["owner_occupied"] else ""))

        if landlord:
            with st.container(border=True):
                st.markdown(f"**Owner network: {landlord['network_name']}**")
                st.markdown(f"{int(landlord['n_buildings'])} buildings · "
                            f"{int(landlord['n_owner_names'])} owner name(s)")
                if landlord.get("landlord_issue_percentile") is not None and not pd.isna(landlord["landlord_issue_percentile"]):
                    st.markdown(f"Their buildings vs. comparable buildings: "
                                f"**{pct_text(landlord['landlord_issue_percentile'])}** on average "
                                f"({int(landlord['n_ranked_buildings'])} buildings ranked)")
                # Decision #11: only public (company/institution) names are listed;
                # private individuals appear as a count.
                names = landlord.get("owner_names")
                n_people = int(landlord.get("n_individual_names") or 0)
                if int(landlord["n_owner_names"]) > 1 and isinstance(names, str):
                    with st.expander("Names this owner uses"):
                        st.write(names.replace(" | ", "  \n"))
                        if n_people:
                            st.caption(f"Plus {n_people} individual owner name(s), not shown.")
                        if isinstance(landlord.get("shared_mailing_addresses"), str):
                            st.caption(f"Linked by shared tax-bill mailing address: {landlord['shared_mailing_addresses']}")
                port = q("""select l.address, l.neighborhood, l.building_type, l.violations_open, l.violations_recent,
                                   l.requests_recent, l.issue_percentile
                            from mart_lots l where l.network_id = ? and not l.is_condo
                            order by l.issue_percentile desc nulls last""", [landlord["network_id"]])
                if len(port) > 1:
                    st.caption("Their other buildings")
                    st.dataframe(port, hide_index=True, width="stretch",
                                 column_config={"issue_percentile": st.column_config.ProgressColumn(
                                     "Issue percentile", min_value=0, max_value=1, format="%.2f")})

        st.subheader("Add to shortlist")
        with st.form(f"add_{lot_id}_{unit_pid}"):
            rent = st.number_input("Monthly rent ($)", min_value=0, step=50)
            beds = st.number_input("Bedrooms", min_value=0, max_value=10, value=3)
            link = st.text_input("Listing link")
            if st.form_submit_button("Add"):
                st.session_state.shortlist.append(dict(
                    lot_id=lot_id, unit_pid=unit_pid,
                    address=lot["address"] + (f" #{unit['unit']}" if unit else ""),
                    rent=rent, beds=beds, link=link))
                st.success("Added. See the Compare tab.")


with tab_check:
    text = st.text_area("Paste an address, or the whole listing text",
                        placeholder="e.g. 45 Hemenway St #3, Boston MA 02115\n"
                                    "or paste the listing: 'Sunny 3BR in Fenway! 45 Hemenway St Unit 3 ...'",
                        height=90)
    if text:
        parsed = parse_address(text)
        if not parsed.ok:
            st.warning("Couldn't find a street address in that. Try just the number and street, e.g. '45 Hemenway St'.")
        else:
            cands = find_candidates(get_con(), parsed)
            if not cands:
                st.warning(f"No Boston address matches **{parsed.label()}**. Is it in Boston proper "
                           "(not Cambridge, Somerville or Brookline)?")
            else:
                labels = [f"{c.display_address}" + (f" · {c.neighborhood}" if c.neighborhood else "")
                          + (f" {c.zip5}" if c.zip5 else "") for c in cands]
                choice = 0
                if cands[0].score < 100 or len(cands) > 1:
                    choice = st.radio(f"Did you mean… (read as: {parsed.label()})", range(len(cands)),
                                      format_func=lambda i: labels[i], horizontal=False)
                c = cands[choice]
                show_report(c.lot_id, c.unit_pid)


# ------------------------------------------------------------------ landlord tab
with tab_landlord:
    name = st.text_input("Owner or LLC name (from a lease, listing or the report)")
    if name:
        hits = q("""select network_id, network_name, n_buildings, n_ranked_buildings, n_owner_names,
                           landlord_issue_percentile
                    from mart_owner_networks
                    where owner_names ilike '%' || ? || '%'
                    order by n_buildings desc limit 25""", [name.strip()])
        if hits.empty:
            st.info("No owner by that name.")
        else:
            st.dataframe(hits.drop(columns=["network_id"]), hide_index=True, width="stretch")
            pick = st.selectbox("Show buildings for", hits["network_id"],
                                format_func=lambda n: hits.set_index("network_id").loc[n, "network_name"])
            st.dataframe(q("""select address, neighborhood, building_type, violations_open, violations_recent,
                                     requests_recent, issue_percentile
                              from mart_lots where network_id = ? and not is_condo
                              order by issue_percentile desc nulls last""", [pick]),
                         hide_index=True, width="stretch")


# ------------------------------------------------------------------ compare tab
with tab_compare:
    sl = st.session_state.shortlist
    if not sl:
        st.info("Check an address and click **Add** to compare places side by side.")
    else:
        people = st.number_input("People splitting rent", min_value=1, max_value=10, value=3)
        rows = []
        for item in sl:
            lot = one("select * from mart_lots where lot_id = ?", [item["lot_id"]])
            ll = one("select * from mart_owner_networks where network_id = ?", [lot.get("network_id")]) \
                if lot.get("network_id") else None
            rows.append({
                "Address": item["address"],
                "Rent": item["rent"],
                "Per person": round(item["rent"] / people) if item["rent"] else None,
                "Beds": item["beds"],
                "Building vs similar": pct_text(lot.get("issue_percentile"),
                                             lot["violations_recent"] + lot["requests_recent"]),
                "Open violations": lot["violations_open"],
                "Heat issues": lot["viol_heat_recent"] + lot["req_heat_recent"],
                "Pest issues": lot["viol_pests_recent"] + lot["req_pests_recent"],
                "Landlord vs similar": pct_text(ll.get("landlord_issue_percentile")) if ll else "n/a",
                "Link": item["link"],
            })
        df = pd.DataFrame(rows)
        st.dataframe(df, hide_index=True, width="stretch",
                     column_config={"Link": st.column_config.LinkColumn("Link")})
        st.download_button("Download as CSV", df.to_csv(index=False), "shortlist.csv")
        st.caption("The shortlist lives in this browser session for now. "
                   "Saving it to a shared Google Sheet is on the roadmap.")
