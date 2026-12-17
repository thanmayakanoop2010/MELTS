const menuButton = document.querySelector('.menu-button');
const navigation = document.querySelector('.main-nav');

if (menuButton && navigation) {
  menuButton.addEventListener('click', () => {
    const open = menuButton.getAttribute('aria-expanded') === 'true';
    menuButton.setAttribute('aria-expanded', String(!open));
    navigation.classList.toggle('open', !open);
  });
  navigation.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      navigation.classList.remove('open');
      menuButton.setAttribute('aria-expanded', 'false');
    });
  });
}

document.querySelectorAll('.reveal').forEach((element) => element.classList.add('visible'));

document.querySelectorAll('.gallery-item').forEach((item) => {
  item.addEventListener('click', () => {
    const existing = document.querySelector('.gallery-lightbox');
    if (existing) existing.remove();
    const lightbox = document.createElement('div');
    lightbox.className = 'gallery-lightbox';
    lightbox.innerHTML = `<button type="button" aria-label="Close photo">×</button><img src="${item.dataset.fullImage}" alt="Expanded workshop photo">`;
    document.body.appendChild(lightbox);
    lightbox.querySelector('button').addEventListener('click', () => lightbox.remove());
    lightbox.addEventListener('click', (event) => {
      if (event.target === lightbox) lightbox.remove();
    });
  });
});
