const intro = document.querySelector('.intro');
const stage = intro.querySelector('.hero-stage');
const canvas = stage.querySelector('.scene-orbits');
const context = canvas.getContext('2d');
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const compact = matchMedia('(max-width: 690px)');
const clamp = value => Math.min(1, Math.max(0, value));
const turns = Math.PI * 2;
const rings = [
  {radius: .86, depth: .03, tilt: .58, start: .21, sweep: .72},
  {radius: 1.10, depth: -.15, tilt: -.24, start: .52, sweep: .57},
  {radius: 1.26, depth: .17, tilt: .91, start: .72, sweep: .66},
];

let enabled = false;
let visible = true;
let frame = 0;
let start = 0;
let distance = 1;
let width = 0;
let height = 0;

function drawOrbits(progress) {
  if (!context || !width || !height) return;
  context.clearRect(0, 0, width, height);
  const small = compact.matches;
  const size = Math.min(width * (small ? .44 : .24), height * .41);
  const originX = width * (small ? .52 : .74) - size * progress * .16;
  const originY = height * (small ? .72 : .52) - size * progress * .07;
  const zoom = size * (1 + progress * .21);
  const focalLength = size * 3.8;

  for (const [index, ring] of rings.entries()) {
    const turn = ring.tilt + progress * (index % 2 === 0 ? -.63 : .42);
    const cosTilt = Math.cos(turn);
    const sinTilt = Math.sin(turn);
    const bank = -.3 + progress * .46;
    const cosBank = Math.cos(bank);
    const sinBank = Math.sin(bank);
    let nodeX = 0;
    let nodeY = 0;
    context.beginPath();
    for (let step = 0; step <= 76; step++) {
      const phase = (ring.start + step / 76 * ring.sweep) * turns;
      const x = Math.cos(phase) * ring.radius;
      const y = Math.sin(phase) * ring.radius;
      const tiltedX = x * cosTilt;
      const z = (x * sinTilt + ring.depth) * zoom;
      const perspective = focalLength / (focalLength - z);
      const px = originX + (tiltedX * cosBank - y * sinBank) * zoom * perspective;
      const py = originY + (tiltedX * sinBank + y * cosBank) * zoom * perspective;
      if (step === 0) context.moveTo(px, py);
      else context.lineTo(px, py);
      if (step === Math.round(18 + progress * 41)) {
        nodeX = px;
        nodeY = py;
      }
    }
    context.lineWidth = index === 0 ? 1.3 : .75;
    context.strokeStyle = `rgba(133, 222, 255, ${.22 + progress * .35 - index * .045})`;
    context.stroke();
    context.beginPath();
    context.arc(nodeX, nodeY, index === 0 ? 3.3 : 2.3, 0, turns);
    context.fillStyle = '#b8edff';
    context.fill();
  }
}

function render() {
  frame = 0;
  if (!enabled) return;
  const progress = clamp((window.scrollY - start) / distance);
  intro.style.setProperty('--progress', progress.toFixed(4));
  drawOrbits(progress);
}

function schedule() {
  if (enabled && visible && !frame) frame = requestAnimationFrame(render);
}

function resize() {
  if (!enabled) return;
  const top = parseFloat(getComputedStyle(stage).top) || 0;
  start = intro.getBoundingClientRect().top + window.scrollY - top;
  distance = Math.max(1, intro.clientHeight - stage.clientHeight);
  width = stage.clientWidth;
  height = stage.clientHeight;
  const resolution = Math.min(devicePixelRatio || 1, compact.matches ? 1.25 : 1.5);
  canvas.width = Math.round(width * resolution);
  canvas.height = Math.round(height * resolution);
  context?.setTransform(resolution, 0, 0, resolution, 0, 0);
  schedule();
}

function updatePreference() {
  enabled = !reduceMotion.matches;
  intro.classList.toggle('motion-active', enabled);
  if (enabled) resize();
  else {
    cancelAnimationFrame(frame);
    frame = 0;
    intro.style.removeProperty('--progress');
    context?.clearRect(0, 0, width, height);
  }
}

if ('IntersectionObserver' in window) {
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  }, {rootMargin: '120px 0px'}).observe(intro);
}
if ('ResizeObserver' in window) new ResizeObserver(resize).observe(stage);
window.addEventListener('scroll', schedule, {passive: true});
window.addEventListener('resize', resize);
reduceMotion.addEventListener('change', updatePreference);
updatePreference();
