"""Group property owners into "networks": owners that are probably the same landlord.

This is entity resolution: different records that refer to one real-world
entity. Landlords often hold each building in a separate LLC
("41 HEMENWAY LLC", "SUNRISE HOLDINGS LLC"...), but the tax bills for all of
them go to the same mailing address. We use that.

How it works
------------
1. Each parcel's owner becomes an "owner key":
     - companies/trusts: their normalized name ("SUNRISE HOLDINGS")
     - people:           name + mailing address, because two different people
                         can share a common name like "NGUYEN THANH"
2. Two owner keys are linked if they share a mailing address
   (street + ZIP, unit included, so condo neighbors don't get merged).
3. Mailing addresses used by too many different owners (a big management
   company, a law firm, a bank) are NOT used as links, otherwise they'd glue
   unrelated landlords together. The cutoff is the
   `max_owners_per_mailing_address` var.
4. Linked owners form a network: we find connected groups with union-find
   (the same idea as "connected components" in a graph).

Condo "main" parcels are skipped: their owner is the condo association,
not a landlord.

This is a dbt Python model: dbt runs it like a SQL model, hands it the
upstream table as a DataFrame, and saves whatever DataFrame it returns.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict

import pandas as pd


class UnionFind:
    """Tracks which items have been merged into the same group."""

    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # path halving keeps trees flat
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def owner_key(row) -> str:
    if row.owner_is_entity:
        return "E|" + row.owner_norm
    return f"P|{row.owner_norm}|{row.mail_key or 'NO MAIL'}"


def model(dbt, session):
    dbt.config(materialized="table")
    max_owners = int(dbt.config.get("max_owners_per_mailing_address") or 60)

    df = dbt.ref("stg_assessment").df()
    df = df[(~df["is_condo_main"].fillna(False)) & df["owner_norm"].notna()].copy()

    df["mail_key"] = df["mail_street_norm"].fillna("") + "|" + df["mail_zip5"].fillna("")
    df.loc[df["mail_street_norm"].isna(), "mail_key"] = None
    df["owner_key"] = df.apply(owner_key, axis=1)

    uf = UnionFind()
    for key in df["owner_key"].unique():
        uf.find(key)

    # owners per mailing address
    owners_at = df.dropna(subset=["mail_key"]).groupby("mail_key")["owner_key"].unique()
    hubs = set()
    for mail_key, owners in owners_at.items():
        if len(owners) > max_owners:
            hubs.add(mail_key)  # too generic to trust as evidence of common ownership
            continue
        first = owners[0]
        for other in owners[1:]:
            uf.union(first, other)

    df["network_root"] = df["owner_key"].map(uf.find)

    # describe each network
    rows = []
    for root, g in df.groupby("network_root"):
        name_counts = g["owner_name"].value_counts()
        owner_names = list(name_counts.index)
        shared_mail = sorted(
            {m for m in g["mail_key"].dropna() if m not in hubs and owners_at.get(m) is not None and len(owners_at[m]) > 1}
        )
        rows.append(
            {
                "network_root": root,
                "network_id": "N" + hashlib.md5(root.encode()).hexdigest()[:10],
                "network_name": owner_names[0],
                "n_owner_names": len(owner_names),
                "owner_names": " | ".join(owner_names[:25]),
                "shared_mailing_addresses": " | ".join(m.replace("|", " ") for m in shared_mail[:10]),
                "n_parcels": len(g),
            }
        )
    networks = pd.DataFrame(rows)

    out = df.merge(networks, on="network_root", how="left")
    out["mailing_address_is_hub"] = out["mail_key"].isin(hubs)
    return out[
        [
            "pid",
            "lot_id",
            "owner_name",
            "owner_key",
            "owner_is_entity",
            "mail_key",
            "mailing_address_is_hub",
            "network_id",
            "network_name",
            "n_owner_names",
            "owner_names",
            "shared_mailing_addresses",
            "n_parcels",
        ]
    ]
