# Visual design

How the game looks: the art direction, a clickable prototype and the art it uses.

These files are reference for whoever builds the UI. Images the running game uses do not live here. Copy the ones you need into `web-app/static/` with the code that serves them.

## Start here

- **Live prototype:** <https://claude.ai/artifact/Q29GcNsjLHjWqotoQPuJX5>. Click around it first. The screenshots below are taken from it.
- [`art-direction.jpg`](art-direction.jpg): the whole look on one board. The Meadow, what to do and avoid, colours, blobs, biome maps and UI pieces.
- [`page-flow.png`](page-flow.png): which button opens which pop-up.

## How the game screen works

- **The Meadow is the home screen.** The player looks down on it from above, like a god. Everything else opens as a pop-up over it.
- **No nav menu.** Game pieces, not web pieces: no nav bar, no page-after-page, no long text panels.
- **Profile** is the round button in the top left corner.
- **Top right:** the game speed, the love bar, the Meadow's room, the deity points and Achievements. Always call them "deity points", never "gems".
- **Map** and **Family** are big buttons in the bottom left. **Matchmake** and **News** are in the bottom right.
- **Tap a blob** to give it love. **Press and hold** or **right-click** a blob to open its info pop-up. **Press and drag** a blob to move it.
- **The Woods and the Desert are shown as maps**, in the same painted style as the Meadow. The trail and its three checkpoints appear only as far as the world's blobs have gone.

## The feel

- Soft, painted cartoon. Simple, not text-heavy.
- Soft colours with a little punch. Pastel, but never washed out.
- It should feel alive: blobs bob, clouds drift, grass sways.
- No buildings in the Meadow.
- Blobs are glossy jelly with a dark outline, rosy cheeks and a small smile. A blob's element changes its look, but body, face and outline stay the same family.

## Colours and type

| Use | Colour |
|---|---|
| Ink outline and text | `#3b2a4f` |
| Panel cream | `#fff7e6` |
| Main button | `#ffd36b` |
| Love | `#ff8fb3` |
| Energy | `#7cc4f0` |
| Health | `#8ed36b` |
| Deity points | `#b38cf5` |

Lettering is the Fredoka font from Google Fonts.

## Screens

From the prototype, in [`screens/`](screens/):

| File | What it shows |
|---|---|
| [`home.jpg`](screens/home.jpg) | The Meadow home screen with the corner buttons |
| [`blob.jpg`](screens/blob.jpg) | A blob's info pop-up (press and hold) |
| [`map.jpg`](screens/map.jpg) | The map pop-up |
| [`tree.jpg`](screens/tree.jpg) | The family tree pop-up |
| [`deity.jpg`](screens/deity.jpg) | Spending deity points |
| [`profile.jpg`](screens/profile.jpg) | The profile pop-up |

Numbers, names and prices in the screens are made up for the prototype. The real ones come from `docs/game-spec.md`.

## Art

In [`art/`](art/):

- `meadow.jpg` and `meadow-golden.jpg`: the Meadow from above, by day and at golden hour. Time of day changes the light, never the style.
- `map-whispering-woods.jpg` and `map-sunscorch-desert.jpg`: the two biome maps.
- `blob-*.png`: eight blobs with transparent backgrounds.

## Logo

The official name is **Blob god**, with a lower-case g. The logo mockup is in [`logo/`](logo/):

- [`blob-god-logo.svg`](logo/blob-god-logo.svg): the main mockup. A green slime with the halo and wings of the "light" element and its normal face (dot eyes and a small smile), with "Blob god" written underneath.

The slime is drawn by the blob code of the "12-painted-world" animation prototype (genes: hue 125, size 100, two eyes, no legs or spikes), with the dark daylight outline that prototype uses. That prototype is not in the repository yet.

The lettering uses the Fredoka font from Google Fonts. It only loads when the SVG is opened on its own in a browser. Elsewhere a rounded fallback font is used, so turn the text into outlines before using the logo in the game.
