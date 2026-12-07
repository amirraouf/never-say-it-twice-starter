function renderTodos(list, todos) {
  list.innerHTML = todos.map((t) => `<li>${t.text}</li>`).join("");
}

module.exports = { renderTodos };
