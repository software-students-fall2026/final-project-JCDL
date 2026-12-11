# Visual design

Status: placeholder. To be written.

How the game looks: style notes, palettes, mockups and reference art. Large source files stay outside the repository and are linked from here.

Images and other files the running game uses do not belong here. They live with the code that serves them, in `web-app/static/`.

## Logo

The official name is **Blob god**, with a lower-case g. The logo mockups are in [`logo/`](logo/):

- [`blob-god-logo.svg`](logo/blob-god-logo.svg): the main mockup. A green slime with the halo and wings of the "light" element and its normal face (dot eyes and a small smile), sitting on a dark plate that reads "Blob god", so the blob overlaps the lettering.
- [`alternatives/`](logo/alternatives/): the dome-shaped body, and the plain slime with no wings or halo and a happy face.

The slime is drawn by the blob code of the "12-painted-world" animation prototype (genes: hue 125, size 100, two eyes, no legs or spikes), with the dark daylight outline that prototype uses. That prototype is not in the repository yet.

The lettering uses the Teko font from Google Fonts, chosen as the closest free match to a blocky "gaming" style carina picked. It only loads when the SVG is opened on its own in a browser. Elsewhere a fallback font is used, so turn the text into outlines before using the logo in the game. The alternatives still use the earlier rounded lettering.
