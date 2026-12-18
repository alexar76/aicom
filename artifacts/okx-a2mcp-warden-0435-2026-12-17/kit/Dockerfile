# okx-a2mcp (2026-12-17): WARDEN 0.35.0 -> 0.43.5 (static scan ruleset 23 -> 25) for warden_scan and the checks built on it.
# FROM the running gateway image, whose src/ and installed packages equal main before the pin (checked by build.sh).
# The package is the release archive npm serves (sha256 c891fea9..., integrity as in main's lock); it has no dependencies,
# so replacing its folder is what `npm ci` would do. package.json and package-lock.json become main's.
ARG BASE
FROM ${BASE}
USER root
RUN rm -rf /app/node_modules/@aimarket/warden
COPY --chown=root:root package/ /app/node_modules/@aimarket/warden/
COPY --chown=root:root package.json package-lock.json /app/
RUN node -e "const fs=require('fs');const want=JSON.parse(fs.readFileSync('/app/package-lock.json','utf8')).packages['node_modules/@aimarket/warden'];const p='/app/node_modules/.package-lock.json';const h=JSON.parse(fs.readFileSync(p,'utf8'));const e=h.packages['node_modules/@aimarket/warden'];if(!e||!want)process.exit(1);e.version=want.version;e.resolved=want.resolved;e.integrity=want.integrity;fs.writeFileSync(p,JSON.stringify(h,null,2)+'\n');" \
 && find /app/node_modules/@aimarket/warden -type d -exec chmod 755 {} + && find /app/node_modules/@aimarket/warden -type f -exec chmod 644 {} +
USER node
RUN node --input-type=module -e "const s = await import('/app/src/services.js'); if (s.WARDEN_VERSION !== '0.43.5' || s.STATIC_SCAN_RULESET_VERSION !== '25') { console.error(s.WARDEN_VERSION, s.STATIC_SCAN_RULESET_VERSION); process.exit(1); } const { createApp } = await import('/app/src/app.js'); createApp({ publicUrl: 'https://modelmarket.dev' });"
