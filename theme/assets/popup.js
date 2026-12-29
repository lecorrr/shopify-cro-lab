// Asks once per browser, and not whoever has already come as far as the cart.
class NewsletterPopup extends HTMLElement {
  connectedCallback() {
    if (localStorage.getItem('newsletter') || location.pathname.startsWith('/cart')) return;
    const dialog = this.querySelector('dialog');
    dialog.addEventListener('close', () => localStorage.setItem('newsletter', 'asked'));
    this.addEventListener('submit', () => localStorage.setItem('newsletter', 'asked'));
    this.timer = setTimeout(() => dialog.showModal(), Number(this.dataset.after) * 1000);
  }

  disconnectedCallback() {
    clearTimeout(this.timer);
  }
}

customElements.define('newsletter-popup', NewsletterPopup);
