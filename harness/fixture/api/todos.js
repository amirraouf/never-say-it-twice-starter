const db = require("./db").connect();
const todos = (db.tables.todos = []);

function addTodo(userId, text) {
  const todo = { id: todos.length + 1, userId, text, done: false };
  todos.push(todo);
  return todo;
}

module.exports = { addTodo };
