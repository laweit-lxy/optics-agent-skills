const menu = document.querySelector('header button');
const sections = document.querySelector('#sections');
menu.hidden = false;
menu.addEventListener('click', () => {
  menu.setAttribute('aria-expanded', menu.getAttribute('aria-expanded') !== 'true');
});
sections.addEventListener('click', event => {
  if (event.target.closest('a')) menu.setAttribute('aria-expanded', 'false');
});
menu.parentElement.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    menu.setAttribute('aria-expanded', 'false');
    menu.focus();
  }
});

for (const block of document.querySelectorAll('pre[data-command]')) {
  const code = block.querySelector('code');
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = 'Copy';
  button.setAttribute('aria-label', `Copy ${block.dataset.command}`);
  const status = document.createElement('span');
  status.setAttribute('role', 'status');
  let reset;
  button.addEventListener('click', async () => {
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(code.textContent);
      status.textContent = 'Copied';
    } catch {
      window.getSelection().selectAllChildren(code);
      status.textContent = 'Text selected. Use your device’s Copy command.';
    }
    reset = setTimeout(() => { status.textContent = ''; }, 4000);
  });
  block.prepend(button, status);
}

// Keep the SVG links usable without JavaScript and for opening a new tab.
if (typeof HTMLDialogElement !== 'undefined' && HTMLDialogElement.prototype.showModal) {
  const dialog = document.createElement('dialog');
  dialog.innerHTML = `
    <div class="tools">
      <button type="button" aria-label="Zoom out">−</button>
      <button type="button" aria-label="Zoom in">+</button>
      <button type="button">Fit</button>
      <a>SVG</a>
      <button type="button" autofocus>Close</button>
    </div>
    <div class="viewport" tabindex="0" role="region" aria-label="Scroll figure">
      <img draggable="false" alt="">
    </div>`;
  document.body.append(dialog);
  const [minus, plus, fit, close] = dialog.querySelectorAll('button');
  const viewport = dialog.querySelector('.viewport');
  const image = viewport.querySelector('img');
  let aspect;
  function resize(width) {
    const min = Math.floor(Math.min(viewport.clientWidth, viewport.clientHeight * aspect));
    const max = Math.max(min, 3840);
    const next = Math.max(min, Math.min(max, Math.round(width)));
    const centerX = (viewport.scrollLeft + viewport.clientWidth / 2) / image.width;
    const centerY = (viewport.scrollTop + viewport.clientHeight / 2) / image.height;
    const x = image.width <= viewport.clientWidth ? 0.5 : centerX;
    const y = image.height <= viewport.clientHeight ? 0.5 : centerY;
    image.style.width = `${next}px`;
    viewport.scrollLeft = x * image.width - viewport.clientWidth / 2;
    viewport.scrollTop = y * image.height - viewport.clientHeight / 2;
    minus.disabled = fit.disabled = next === min;
    plus.disabled = next === max;
  }
  for (const link of document.querySelectorAll('figure > a')) {
    link.setAttribute('aria-haspopup', 'dialog');
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const source = link.querySelector('img');
      aspect = source.getAttribute('width') / source.getAttribute('height');
      image.alt = source.alt;
      image.src = dialog.querySelector('a').href = link.href;
      image.setAttribute('width', source.getAttribute('width'));
      image.setAttribute('height', source.getAttribute('height'));
      dialog.setAttribute('aria-label', link.textContent.trim());
      dialog.showModal();
      resize(Math.max(960, source.width * 1.5));
      // The flow starts at the top center; the Cooke panels start at the left.
      viewport.scrollTo(source.hasAttribute('data-center') ? (image.width - viewport.clientWidth) / 2 : 0, 0);
    });
  }
  minus.onclick = () => resize(image.width / 1.5);
  plus.onclick = () => resize(image.width * 1.5);
  fit.onclick = () => resize(0);
  close.onclick = () => dialog.close();
  window.addEventListener('resize', () => {
    if (dialog.open) resize(fit.disabled ? 0 : image.width);
  });

  // Touch and keyboard use native scrolling; add grab-to-pan for the mouse.
  viewport.onpointerdown = event => {
    if (event.pointerType !== 'mouse' || event.button !== 0 || event.target !== image) return;
    viewport.setPointerCapture(event.pointerId);
    const x = viewport.scrollLeft + event.clientX;
    const y = viewport.scrollTop + event.clientY;
    viewport.onpointermove = move => viewport.scrollTo(x - move.clientX, y - move.clientY);
  };
  viewport.onlostpointercapture = () => { viewport.onpointermove = null; };
}
