# Aayush Motwani — electrical engineering and software portfolio

[Open the portfolio](https://aayushmotwani.vercel.app/) · [GitHub profile](https://github.com/aayushmotwani-dev)

My German and English portfolio brings together PLC programming, energy systems, XR and web development. Project pages link to source code, demos and screenshots.

[![Aayush Motwani’s engineering portfolio in the light theme, showing project previews and the language and theme controls](img/cv-site.webp)](https://aayushmotwani.vercel.app/)

## Design and interaction

- Visitors can switch between German and English. The site remembers their choice.
- Paper, Ink and 8-bit themes share the same content and navigation.
- The mobile layout includes touch controls, a navigation overlay and optional music.

## The landscapes

![Miniature landscape with a railway bridge, a village, a power line and a solar field](img/valley.webp)

The railway valley at the top and the wind farm at the bottom are built and rendered in Blender by a [Python script](scenery/scenery.py). The page only moves the train and turns the rotors, so they cost almost no computing time.

## The objects next to the titles

Every object comes from my own work: the controller with my star-delta program, the headset with the Take One clapper, the gantry crane from our team project, the oscilloscope with the curve I measured on a summing amplifier, and the console of the Lichttest station. A second [Blender script](objects/objects.py) builds them. For the devices I looked at photos of real products and left out names and logos.

Each object is a set of 24 ready pictures that change while the page scrolls, so there is no extra 3D scene to compute. The crane drives, the clapper claps, the curve runs, and the signal tower turns green when you reach the contact section.

## The control cabinet

[![Control cabinet with a PLC, contactors and wiring next to a motor and an operator station](img/cabinet.webp)](https://aayushmotwani.vercel.app/#cabinet)

The star-delta starter from my Bachelor's runs on the page, with a cabinet modelled in Blender. Visitors can start the motor, make a contactor stick and run the tests against a program with a mistake in it. The same model also runs in Unity, where a test compares the C# version with the one on the page. It is a simulation, no real PLC is connected. [How it is built](cabinet/README.md)

## Tech Stack

- **HTML5**: Semantic structure and accessibility.
- **CSS3**: Vanilla CSS with custom properties (variables), Flexbox/Grid layouts, and modern pseudo-classes (e.g., `:has()`, `:target`).
- **JavaScript (Vanilla)**: For theme switching, language toggling, scroll progress tracking, and interactive states.
- **Hosting**: Deployed via [Vercel](https://vercel.com).

## Project Structure

- `index.html`: The core file containing all structure, inline styles, and logic.
- `scenery/`: Blender script for the two miniature landscapes, by day and by night.
- `objects/`: Blender script for the five objects next to the section titles, and the script that packs their pictures.
- `cabinet/`: The 3D control cabinet: Blender script, model, program, tests and the Unity project.
- `img/`: Project screenshots (WebP), taken from the project repositories.
- `bgm.mp3`: Background music track.
- `vercel.json`: Security headers (CSP, HSTS, X-Frame-Options and others).
- `press-start-2p.woff2`: Custom pixel font for the 8-Bit mode.

## Development

To run this project locally, you don't need any complex build tools. Simply clone the repository and serve it using any local HTTP server.

```bash
# Clone the repository
git clone https://github.com/aayushmotwani-dev/cv-website.git

# Navigate into the project
cd cv-website

# Serve using Python 3
python -m http.server 8000

# Or using Node.js (http-server)
npx http-server
```

Then, open `http://localhost:8000` in your browser.

## License

This project is open-source and available under the [MIT License](LICENSE). Feel free to use the layout as inspiration for your own portfolio!
