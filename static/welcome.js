(() => {
  const stage = document.getElementById('welcome');
  const orb = document.getElementById('welcomeOrb');
  const gaze = orb.querySelector('.welcome-gaze');
  const chat = Array.from(stage.parentElement.children).filter(el => el !== stage);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  let started = false;
  chat.forEach(el => { el.inert = true; });
  orb.focus({ preventScroll: true });

  function look(event) {
    if (started || event.pointerType === 'touch') return;
    const bounds = orb.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width * 100 - 50;
    const y = (event.clientY - bounds.top) / bounds.height * 100 - 38;
    const factor = 10 / Math.max(35, Math.hypot(x, y));
    gaze.style.transform = `translate(${x * factor}px, ${y * factor}px)`;
  }
  window.addEventListener('pointermove', look);
  document.documentElement.addEventListener('pointerleave', () => { gaze.style.transform = ''; });

  function openChat() {
    if (stage.hidden || stage.classList.contains('finished')) return;
    chat.forEach(el => { el.inert = false; });
    stage.classList.add('finished');
    if (reduce.matches) stage.hidden = true;
    else setTimeout(() => { stage.hidden = true; }, 230);
    document.getElementById('input').focus({ preventScroll: true });
  }

  // Anywhere on the splash starts the chat, not just the orb. The orb is a real button inside
  // the stage, so keyboard users (Enter or Space on the focused orb) bubble up to this too.
  stage.addEventListener('click', async () => {
    if (started) return;
    started = true;
    window.removeEventListener('pointermove', look);
    if (reduce.matches) { openChat(); return; }
    gaze.style.transform = '';
    stage.classList.add('departing');
    // Animating `top` here used to force a layout recalculation on every frame (mixing a
    // layout property into the same keyframes as `transform` stops the browser from handing
    // the animation to the compositor thread at all), which is what caused the stutter: a
    // translateY delta on top of the orb's fixed `top:85%` anchor keeps this compositor-only.
    const h = stage.clientHeight;
    const dy = pct => (pct - 85) / 100 * h;
    const pullback = orb.animate([
      { transform:`translateY(${dy(85)}px) scale(1)` },
      { transform:`translateY(${dy(51)}px) scale(.45)`, offset:.72 },
      { transform:`translateY(${dy(50)}px) scale(.40)` }
    ], { duration:2150, easing:'cubic-bezier(.22,.65,.3,1)', fill:'forwards' });
    await pullback.finished;
    stage.classList.add('winking');
    orb.setAttribute('aria-disabled', 'true');
    setTimeout(() => openChat(), 1200);
  });
})();
