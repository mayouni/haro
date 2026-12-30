// Haro's site: the phone menu, the groups of the menu, the first page's programs, and the year in the foot. Nothing else runs here.
(function () {
  var button = document.querySelector('.menu-btn');
  var nav = document.getElementById('nav');
  if (button && nav) {
    button.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  // a group of the menu opens on a press too, for a finger and for a keyboard; a press elsewhere, or Escape, closes it
  var groups = document.querySelectorAll('.nav-group');
  function closeAll(but) {
    for (var g = 0; g < groups.length; g++) {
      if (groups[g] !== but) {
        groups[g].classList.remove('open');
        groups[g].querySelector('.nav-top').setAttribute('aria-expanded', 'false');
      }
    }
  }
  for (var k = 0; k < groups.length; k++) {
    (function (group) {
      var top = group.querySelector('.nav-top');
      top.addEventListener('click', function () {
        var open = group.classList.toggle('open');
        top.setAttribute('aria-expanded', open ? 'true' : 'false');
        closeAll(group);
      });
    })(groups[k]);
  }
  document.addEventListener('click', function (ev) {
    if (!ev.target.closest || !ev.target.closest('.nav-group')) closeAll(null);
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') closeAll(null);
  });
  // the first page's picture ends with the window, whatever stands above it: the menu, and the Softanza Radar line while it shows
  var hero = document.querySelector('.hero');
  if (hero) {
    var fit = function () {
      hero.style.setProperty('--above', Math.round(hero.getBoundingClientRect().top + window.scrollY) + 'px');
    };
    fit();
    if (window.ResizeObserver) new ResizeObserver(fit).observe(document.body);
    window.addEventListener('resize', fit);
  }
  // the first page's short programs: their titles become the names that choose one; the arrows move along them
  var shows = document.querySelector('.shows');
  if (shows) {
    var held = shows.querySelectorAll('.show');
    var names = document.createElement('div');
    names.className = 'choices';
    names.setAttribute('role', 'tablist');
    names.setAttribute('aria-label', 'Programs in Haro');
    var choose = function (at, move) {
      for (var n = 0; n < held.length; n++) {
        held[n].hidden = n !== at;
        names.children[n].setAttribute('aria-selected', n === at ? 'true' : 'false');
        names.children[n].tabIndex = n === at ? 0 : -1;
      }
      if (move) names.children[at].focus();
    };
    for (var h = 0; h < held.length; h++) {
      (function (at) {
        var name = document.createElement('button');
        name.type = 'button';
        name.id = held[at].id + '-name';
        name.textContent = held[at].querySelector('h3').textContent;
        name.setAttribute('role', 'tab');
        name.setAttribute('aria-controls', held[at].id);
        held[at].setAttribute('role', 'tabpanel');
        held[at].setAttribute('aria-labelledby', name.id);
        name.addEventListener('click', function () { choose(at); });
        name.addEventListener('keydown', function (ev) {
          var step = ev.key === 'ArrowRight' ? 1 : ev.key === 'ArrowLeft' ? -1 : 0;
          if (step) { ev.preventDefault(); choose((at + step + held.length) % held.length, true); }
        });
        names.appendChild(name);
      })(h);
    }
    shows.insertBefore(names, shows.firstChild);
    shows.classList.add('chosen');
    choose(0);
  }
  var years = document.querySelectorAll('.year');
  for (var i = 0; i < years.length; i++) {
    years[i].textContent = String(new Date().getFullYear());
  }
})();
