# Files from other projects

The desk home pages and maps load these from the app itself, so they work without the internet and no other website sees who opens them. Each folder keeps its license, and the version is in its name. They are unchanged copies of the packages in `missionsit/frontend`, without the source map line; the font's stylesheet lists its three files.

To update one, copy the new version from `missionsit/frontend/node_modules` into a new folder, change the paths in `public/js/*.island.js` and `public/css`, and remove the old folder.

| Folder | From | License |
| --- | --- | --- |
| vue | `vue/dist/vue.runtime.esm-browser.prod.js` | MIT |
| leaflet | `leaflet/dist` | BSD-2-Clause |
| markercluster | `leaflet.markercluster/dist` | MIT |
| bricolage-grotesque | `@fontsource-variable/bricolage-grotesque` (the opsz files) | OFL-1.1 |
