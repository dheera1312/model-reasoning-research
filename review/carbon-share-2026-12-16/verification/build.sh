set -e
./node_modules/.bin/tailwindcss -i style.css --content ./app.jsx -o compiled.css --minify
node build.mjs
