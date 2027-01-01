// Finds the variant that fits the chosen size and frame, and shows it.
class ProductPage extends HTMLElement {
  connectedCallback() {
    this.variants = this.read('[data-variants]');
    this.words = this.read('[data-words]');
    this.addEventListener('change', () => this.show(this.chosen()));
  }

  read(selector) {
    return JSON.parse(this.querySelector(selector).textContent);
  }

  chosen() {
    const picked = [...this.querySelectorAll('input[type="radio"]:checked')].map((input) => input.value);
    return this.variants.find((variant) => variant.options.every((option, n) => option === picked[n]));
  }

  show(variant) {
    const button = this.querySelector('[name="add"]');
    const room = this.querySelector('[data-room]');
    const [size, frame] = variant.options;
    this.querySelector('[name="id"]').value = variant.id;
    this.querySelector('[data-price]').textContent = variant.price;
    this.querySelectorAll('.hung').forEach((print) => {
      print.className = `hung hung--${frame === 'No frame' ? 'none' : frame.toLowerCase()}`;
    });
    if (room) {
      const [width, , height] = size.split(' ');
      room.style.setProperty('--width', width);
      room.style.setProperty('--height', height);
    }
    button.disabled = !variant.available;
    button.textContent = variant.available ? this.words.add : this.words.soldOut;
  }
}

customElements.define('product-page', ProductPage);
