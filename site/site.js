const tabs = [...document.querySelectorAll('[role="tab"]')];

function activate(next, focus = false) {
  for (const tab of tabs) {
    const active = tab === next;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute('aria-controls')).hidden = !active;
  }
  if (focus) next.focus();
}

for (const [index, tab] of tabs.entries()) {
  tab.addEventListener('click', () => activate(tab));
  tab.addEventListener('keydown', event => {
    const keys = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1};
    let next = index;
    if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = tabs.length - 1;
    else if (event.key in keys) next = (index + keys[event.key] + tabs.length) % tabs.length;
    else return;
    event.preventDefault();
    activate(tabs[next], true);
  });
}

const hero = document.querySelector('.hero');
const shouldAnimate = matchMedia('(pointer: fine) and (prefers-reduced-motion: no-preference)');
let frame = 0;
hero.addEventListener('pointermove', event => {
  if (!shouldAnimate.matches) return;
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(() => {
    const {left, top, width, height} = hero.getBoundingClientRect();
    hero.style.setProperty('--art-x', ((event.clientX - left) / width - .5) * 19 + 'px');
    hero.style.setProperty('--art-y', ((event.clientY - top) / height - .5) * 14 + 'px');
  });
}, {passive: true});
hero.addEventListener('pointerleave', () => {
  cancelAnimationFrame(frame);
  hero.style.removeProperty('--art-x');
  hero.style.removeProperty('--art-y');
});

const revealPreference = matchMedia('(prefers-reduced-motion: reduce)');
let revealObserver;
function setupScrollReveal() {
  revealObserver?.disconnect();
  document.documentElement.classList.toggle('scroll-ready', !revealPreference.matches && 'IntersectionObserver' in window);
  if (!document.documentElement.classList.contains('scroll-ready')) return;
  revealObserver = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add('shown');
      revealObserver.unobserve(entry.target);
    }
  }, { threshold: .12 });
  for (const node of document.querySelectorAll('[data-reveal]:not(.shown)')) revealObserver.observe(node);
}
revealPreference.addEventListener('change', setupScrollReveal);
setupScrollReveal();
