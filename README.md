# Aayush Motwani — electrical engineering and software portfolio

[Open the portfolio](https://aayushmotwani.vercel.app/) · [GitHub profile](https://github.com/aayushmotwani-dev)

My German and English portfolio brings together PLC programming, energy systems, XR and web development. Project pages link to source code, demos and screenshots.

[![Aayush Motwani’s engineering portfolio in the light theme, showing project previews and the language and theme controls](img/cv-site.webp)](https://aayushmotwani.vercel.app/)

## Design and interaction

- Visitors can switch between German and English. The site remembers their choice.
- Paper, Ink and 8-bit themes share the same content and navigation.
- The mobile layout includes touch controls, a navigation overlay and optional music.

## Tech Stack

- **HTML5**: Semantic structure and accessibility.
- **CSS3**: Vanilla CSS with custom properties (variables), Flexbox/Grid layouts, and modern pseudo-classes (e.g., `:has()`, `:target`).
- **JavaScript (Vanilla)**: For theme switching, language toggling, scroll progress tracking, and interactive states.
- **Hosting**: Deployed via [Vercel](https://vercel.com).

## Project Structure

- `index.html`: The core file containing all structure, inline styles, and logic.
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
