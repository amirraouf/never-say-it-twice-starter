const db = require("./db").connect();
const users = (db.tables.users = new Map());

function createUser(name) {
  const user = { id: users.size + 1, name };
  users.set(user.id, user);
  return user;
}

function listUsers() {
  return [...users.values()];
}

module.exports = { createUser, listUsers };
