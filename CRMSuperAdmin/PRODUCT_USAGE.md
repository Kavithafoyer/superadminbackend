# Customer activity tracking

The CRM and HRM adapters run after tenant resolution. They record successful tenant login requests and successful authenticated requests for mapped modules. A module event measures API use, including background requests. It does not prove that a person opened a screen.

## Configuration

- Set PEGATTO_USAGE_URL to the HTTPS endpoint ending in /pegatto_superadmin/superadmin/TrackEventAPI/ and PEGATTO_USAGE_KEY to a distinct server secret for each source. An empty URL disables the adapter. Only loopback accepts HTTP.
- On Super Admin set PEGATTO_USAGE_CRM_KEY and PEGATTO_USAGE_PEOPLE_KEY to the corresponding values through the deployment secret manager. Keep keys out of frontend bundles, source control, proxy logs and error reports.
- Local development falls back to the current user's .pegatto-usage directory. The receiver reads receiver.json and each adapter reads only its own crm.json or people.json. Restart product workers after changing configuration.
- The CRM tenant middleware requires the registry containing Instance_CreationUserAdmin. Supply PEGATTO_REGISTRY_DB_NAME, PEGATTO_REGISTRY_DB_USER, PEGATTO_REGISTRY_DB_PASSWORD, PEGATTO_REGISTRY_DB_HOST and optionally PEGATTO_REGISTRY_DB_PORT with read-only registry access. HRM uses its existing Superadmin connection. Never guess the tenant database from a customer name.
- Confirm the customer's lifecycle profile has an exact subdomain, database name, linked account, supported product and Active or Trial status. Ambiguous and unmatched mappings are rejected. No subscriptions are created by tracking.
- Only the CRM and People adapters are installed. Confirm the backend serving each product before enabling additional sources.

## Verify

Sign in to a test tenant via its auth_token route and use a mapped module such as Leads or Employees. Check the customer Usage tab for one login, one distinct user and one module. Repeat a module request and verify the user count stays the same. Confirm a second customer is unaffected. Failed logins must not appear.

Events use a bounded in-memory queue. Failed deliveries, worker restarts and queue overflow can lose events. Monitor the product usage delivery warnings and receiver failures. Use durable delivery with deduplication before relying on counts for billing. The previous anonymous TrackEventAPI call is no longer supported. Product requests require server credentials and legacy manual requests require staff authentication.
