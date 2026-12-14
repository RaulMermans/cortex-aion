# Private web container preparation

The operator created an internal Consumption Container App for the frontend in the existing API environment. The API has passed a live Foundry invocation and an OIDC deployment. Both services must remain internal until actual inbound authentication and explicit operator authorization are implemented and tested.

The generic Next.js standalone image reads API_INTERNAL_URL at server runtime. Browser requests under /cortex/api/... are forwarded only to the configured API origin, with no browser-supplied identity headers and no automatic redirect following. This is a private development proxy, not a production authorization boundary. Legacy /api paths remain supported. No enterprise data or secrets are included in the build context.

## Local validation

Build with docker build -f apps/web/Dockerfile -t cortex-web:dev apps/web. The web-container workflow builds both images, checks the proxied health endpoint and synthetic workspace, creates a demo conversation through the proxy, and verifies a non-API path is rejected. Existing CI runs application E2E tests.

## Azure (operator)

After main CI and a successful manual web-container publish, verify the GHCR web image visibility and copy the exact image digest from the workflow summary. Set the frontend's internal ingress target port to 3000. Update the existing web Container App with the published image digest and API_INTERNAL_URL=http://<existing-api-app-name> (same environment; no port suffix). Keep min replicas 0 and max 1 outside active testing. Temporarily scale to one to perform an internal shell smoke test. Restore zero when finished. Do not expose the frontend publicly or grant the existing API deployment identity wider permissions yet. Web CD and public authentication are separate gates.

No user identity boundary exists yet; any reachable caller of the internal gateway would act with the configured local API identity. Do not attach real enterprise data, enable external ingress, or advertise public access before verifying anonymous and unauthorized authenticated requests are denied.
