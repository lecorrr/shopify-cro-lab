// What Shopify gives to a custom pixel. Written there as globals, not as arguments.
import type { ExtensionApi } from '@shopify/web-pixels-extension';

declare global {
  const analytics: ExtensionApi['analytics'];
  const browser: ExtensionApi['browser'];
  const init: ExtensionApi['init'];
  /** The three above are taken out of it. The rest is only here. */
  const api: ExtensionApi;
}
