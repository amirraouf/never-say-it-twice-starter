// Old todo page, kept until the redesign ships.
const TITLE = "Todos";

function renderPage(root) {
  root.innerHTML = `<h1>${TITLE}</h1>`;
}

module.exports = { renderPage };
