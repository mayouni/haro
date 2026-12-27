// Haro's site: the phone menu, the groups of the menu, and the year in the foot. Nothing else runs here.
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
  var years = document.querySelectorAll('.year');
  for (var i = 0; i < years.length; i++) {
    years[i].textContent = String(new Date().getFullYear());
  }
})();
