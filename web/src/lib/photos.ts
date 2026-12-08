// Photos from Unsplash (free to use under the Unsplash License), served from Unsplash's
// image CDN so each screen gets a size that fits it.
const unsplash = (id: string) => (w: number) => `https://images.unsplash.com/photo-${id}?auto=format&fit=crop&w=${w}&q=70`;

export const PHOTOS = {
  fields: {
    src: unsplash("1560603248-7a0649f99bed"),
    alt: "Aerial view of green tea fields in Kenya",
    credit: "Mario Klassen",
    creditUrl: "https://unsplash.com/photos/aerial-photo-of-grass-field-npfM9SbyuKc",
  },
  avocados: {
    src: unsplash("1726177551991-270f9e79b65e"),
    alt: "Hass avocados hanging from a tree",
    credit: "John Cameron",
    creditUrl: "https://unsplash.com/photos/a-bunch-of-avocados-hanging-from-a-tree-zmbzKaJ3C1w",
  },
};

export function srcSet(src: (w: number) => string, widths = [800, 1280, 1920, 2560]) {
  return widths.map((w) => `${src(w)} ${w}w`).join(", ");
}
