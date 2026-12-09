// The website's only door to the database (decision #13).
//
// `server-only` makes the build fail if any browser-side code imports this
// file, so the connection string can never end up in JavaScript sent to a
// visitor. The login is `web_reader`: read-only, and it can only see the
// published tables (sql/web_reader.sql).
import "server-only";
import postgres from "postgres";

declare global {
  // Reuse one pool across hot reloads in development.
  var __leaselensSql: postgres.Sql | undefined;
}

function connect(): postgres.Sql {
  const url = process.env.DATABASE_URL;
  if (!url) {
    throw new Error("DATABASE_URL is not set. See web/README.md.");
  }
  return postgres(url, {
    // Supabase's transaction pooler hands each transaction to whichever real
    // connection is free, so a prepared statement made on one connection
    // wouldn't exist on the next. Turn them off.
    prepare: false,
    max: 5,               // a serverless function serves one request at a time
    idle_timeout: 20,     // seconds; let idle connections go
    connect_timeout: 10,
    ssl: url.includes("localhost") ? false : "require",
    // Postgres `bigint` arrives as a string by default (it can exceed JS's
    // safe integer range). Our counts are small, so read them as numbers.
    types: {
      bigint: { to: 20, from: [20], serialize: (x: number) => String(x), parse: (x: string) => Number(x) },
    },
  });
}

export function sql(): postgres.Sql {
  globalThis.__leaselensSql ??= connect();
  return globalThis.__leaselensSql;
}
