# Private web container preparation

The operator created an internal Consumption Container App for the frontend in the existing API environment. The API has passed a live Foundry invocation and an OIDC deployment. Both services must remain internal until actual inbound authentication and explicit operator authorization are implemented and tested.

The Next.js standalone image uses the established Next rewrite for /cortex/api/... . The API_INTERNAL_URL build argument is baked into the rewrite manifest; the matching runtime environment default is included in the image. Changing the API origin requires a rebuild, not merely a runtime variable change. The workflow derives the non-secret internal service name from AZURE_CONTAINER_APP, with an isolated Docker network alias for smoke tests. This is a private development proxy, not a production authorization boundary. Legacy /api paths remain supported. No enterprise data or secrets are included in the build context.

## Local validation

Build with docker build -f apps/web/Dockerfile --build-arg API_INTERNAL_URL=http://cortex-api -t cortex-web:dev apps/web. Connect both containers to the same test network and run the API under the matching network alias and port. The web-container workflow builds both images, checks the proxied health endpoint and synthetic workspace, creates a demo conversation through the proxy, and verifies a non-API path is rejected. Existing CI runs application E2E tests.

## Azure (operator)

After successful main CI (enforced by the publish job) and a successful manual web-container publish, verify the GHCR web image visibility and copy the exact image digest from the workflow summary. Set the frontend's internal ingress target port to 3000. Update the existing web Container App with the published image digest. The image already contains the matching API origin from the workflow build argument; do not override it with a different value. Keep min replicas 0 and max 1 outside active testing. Temporarily scale to one to perform an internal shell smoke test. Restore zero when finished. Do not expose the frontend publicly or grant the existing API deployment identity wider permissions yet. Web CD and public authentication are separate gates.

No user identity boundary exists yet; any reachable caller of the internal gateway would act with the configured local API identity. Do not attach real enterprise data, enable external ingress, or advertise public access before verifying anonymous and unauthorized authenticated requests are denied.
