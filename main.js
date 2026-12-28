// Tabs and copy buttons. Without this file everything is still there, one below the other.
document.documentElement.classList.add('js');
for (const set of document.querySelectorAll('[data-tabs]')) {
  const panels = [...set.querySelectorAll('[role="tabpanel"]')];
  const list = document.createElement('div');
  list.className = 'tabs';
  list.setAttribute('role', 'tablist');
  list.setAttribute('aria-label', set.dataset.tabs);
  const buttons = panels.map((panel) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.id = 'tab-' + panel.id;
    b.textContent = panel.querySelector('h3').textContent;
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-controls', panel.id);
    panel.setAttribute('aria-labelledby', b.id);
    list.append(b);
    return b;
  });
  const show = (n) => buttons.forEach((b, i) => {
    b.setAttribute('aria-selected', i === n);
    b.tabIndex = i === n ? 0 : -1;
    panels[i].hidden = i !== n;
  });
  buttons.forEach((b, i) => {
    b.addEventListener('click', () => show(i));
    b.addEventListener('keydown', (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      const n = (i + step + buttons.length) % buttons.length;
      show(n);
      buttons[n].focus();
    });
  });
  set.prepend(list);
  show(Math.max(0, panels.findIndex((p) => '#' + p.id === location.hash)));
}
if (navigator.clipboard) {
  for (const box of document.querySelectorAll('.code[data-copy]')) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'copy';
    b.textContent = 'Copy';
    b.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(box.querySelector('code').textContent); b.textContent = 'Copied'; }
      catch { b.textContent = 'Select it by hand'; }
      setTimeout(() => { b.textContent = 'Copy'; }, 1800);
    });
    box.append(b);
  }
}
