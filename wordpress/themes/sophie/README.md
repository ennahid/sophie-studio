# Sophie Studio theme

A small classic WordPress theme for the blog, kept in the repo and mounted read-only into WordPress
(see `docker-compose.yml`). No page builder and no settings to lose: change the look here and deploy.

- **Colours and fonts** come from the logo: cream ground, cocoa type, blush bow. They're CSS variables at the
  top of `style.css`. Fonts (Lora for headings, Nunito Sans for text, chosen for easy reading) are self-hosted in `assets/fonts`.
- **Logo**: `assets/img/logo.png` (bow over the wordmark, the circle removed). To use a different one, upload it in
  Appearance > Customize > Site Identity > Logo; that overrides the built-in file.
- **Menu**: by default it lists the categories that have posts, plus About once that page is published. To control
  it yourself, create a menu in Appearance > Menus and assign it to "Main menu".
- **Home**: newest 3 posts, category circles, the next 6, then a row per category. `front-page.php`.
- **Posts**: a 740px reading column with a 320px sidebar on wide screens (`single.php`, `sidebar.php`). Journey
  by Mediavine places in-content ads by itself and puts its sticky ad at the bottom of the sidebar. Widgets added
  under Appearance > Widgets > Post sidebar replace the default sidebar.
- **Photos**: resized copies are saved as WebP (`functions.php`). After deploying this the first time, run `docker compose run --rm wpcli wp media regenerate --yes` once to convert existing photos. Idea photos are 2:3 on wide screens and square on phones.
- **Pipeline boxes** (disclosure, Our top picks, Editor's take, Get the look, product cards) are restyled in the
  "Boxes the pipeline writes" section of `style.css`. Their class names come from `pipeline/sophie/render.py`.
