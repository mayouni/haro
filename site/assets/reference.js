// The reference's finder: what a reader types hides every row that does not hold it, and every section left with none.
(function () {
  var field = document.getElementById('find');
  var found = document.getElementById('found');
  var rows = Array.prototype.slice.call(document.querySelectorAll('tr.find'));
  var tables = Array.prototype.slice.call(document.querySelectorAll('main .table'));
  var sections = Array.prototype.slice.call(document.querySelectorAll('main section[id]'));
  var texts = rows.map(function (row) { return row.textContent.toLowerCase(); });
  function look() {
    var words = field.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var count = 0;
    rows.forEach(function (row, i) {
      var shown = words.every(function (w) { return texts[i].indexOf(w) >= 0; });
      row.hidden = !shown;
      if (shown) count += 1;
    });
    document.body.classList.toggle('finding', words.length > 0);
    tables.forEach(function (t) { t.classList.toggle('held', words.length > 0 && !!t.querySelector('tr.find:not([hidden])')); });
    sections.forEach(function (s) { s.classList.toggle('held', words.length > 0 && !!s.querySelector('tr.find:not([hidden])')); });
    found.textContent = words.length ? count + (count === 1 ? ' row' : ' rows') : rows.length + ' built-ins, parts and refusals';
  }
  field.addEventListener('input', look);
  look();
})();
