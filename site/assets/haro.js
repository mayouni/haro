// Haro's site: the phone menu, and the year in the foot. Nothing else runs here.
(function () {
  var button = document.querySelector('.menu-btn');
  var nav = document.getElementById('nav');
  if (button && nav) {
    button.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  var years = document.querySelectorAll('.year');
  for (var i = 0; i < years.length; i++) {
    years[i].textContent = String(new Date().getFullYear());
  }
})();
