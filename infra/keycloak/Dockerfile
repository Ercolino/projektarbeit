# Gehärtetes, vorab optimiertes Keycloak-Image inkl. Realm-Konfiguration (für Cloud-Betrieb)
FROM quay.io/keycloak/keycloak:26.4 AS builder
ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true \
    KC_HTTP_RELATIVE_PATH=/auth
RUN /opt/keycloak/bin/kc.sh build

FROM quay.io/keycloak/keycloak:26.4
COPY --from=builder /opt/keycloak/ /opt/keycloak/
# Hinweis: Demo-Benutzer vor Produktivbetrieb aus realm-shop.json entfernen!
COPY realm-shop.json /opt/keycloak/data/import/realm-shop.json
USER 1000
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized", "--import-realm"]

