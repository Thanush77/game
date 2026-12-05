// E4 — can invocations cooperate? Map-reduce needs cross-invocation state.
// Each call adds its partial sum to a running total in the built-in SQLite DB
// and reports how many distinct invocations have contributed and how fast.
// NOTE: the db.* calls below are the documented tgcloud SQLite shape — confirm
// method names against current docs; the logic is what matters.

export default async function (req, ctx) {
  const db = ctx.db;                       // tgcloud-provided SQLite handle
  await db.exec("CREATE TABLE IF NOT EXISTS agg (k TEXT PRIMARY KEY, v REAL, n INTEGER)");
  const add = Number((req.query && req.query.add) || 1);
  await db.exec(
    "INSERT INTO agg (k,v,n) VALUES ('total',?,1) " +
    "ON CONFLICT(k) DO UPDATE SET v=v+?, n=n+1", [add, add]);
  const row = await db.query("SELECT v,n FROM agg WHERE k='total'");
  return { status: 200, body: JSON.stringify({ total: row[0].v, contributors: row[0].n, at: Date.now() }) };
}
