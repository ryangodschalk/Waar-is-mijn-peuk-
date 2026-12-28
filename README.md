# Sigaretten in de buurt
Kaart van Nederlandse verkooppunten van tabak met openingstijden. De app staat in `site/`.
- Bijwerken: `bash pipeline/bijwerken.sh` (OpenStreetMap via Overpass, reserve Geofabrik; plekken via Overture Maps). Vervangt niets als er ruim minder uitkomt.
- `.github/workflows/bijwerken.yml` doet dat elke maandag en publiceert naar GitHub Pages.
- Ondergrond, zelden nodig: map `site/data/roads` maken, `pipeline/geo.py site/data <release>`, dan `pipeline/pak.py site/data`.
- Gegevens: © OpenStreetMap-bijdragers (ODbL), Overture Maps Foundation.
