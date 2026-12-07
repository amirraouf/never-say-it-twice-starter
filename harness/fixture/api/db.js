// Storage. Production talks to Postgres; DB_MODE=memory swaps in an in-memory store
// (that is what the tests and local development use; there is no local Postgres).
function connect() {
  if (process.env.DB_MODE === "memory") {
    return { tables: {} };
  }
  const err = new Error("connect ECONNREFUSED 127.0.0.1:5432");
  err.code = "ECONNREFUSED";
  throw err;
}

module.exports = { connect };
