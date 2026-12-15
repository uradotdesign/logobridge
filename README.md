# Logobridge

[Browse the logos](https://logobridge.co/) in English or German. The logos are public domain (CC0). Each ZIP includes an editable SVG, a PNG and a JPG or PDF.

## Preview

Install Ruby and Bundler, then run these commands and open [localhost:4000](http://127.0.0.1:4000/).

```sh
bundle install
bundle exec jekyll serve
```

Jekyll builds static HTML and CSS with local fonts and no JavaScript. Custom requests open the visitor’s email app.

## Edit and check

Edit copy in `_data/translations.yml`. To add a logo, add a row in `_data/logos.yml`, a 150 × 150 preview in `assets/img/<id>.png` and its matching `assets/logos/<id>.zip`.

```sh
bundle exec jekyll build --safe --strict_front_matter
python3 tests/check_site.py
```

Maintained by Ura Design. [Site code](LICENSE) · [Overpass font](fonts/OFL.txt)
