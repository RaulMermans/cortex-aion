# ADR-019: The public demonstration is a separate, default-deny profile

- Status: Accepted (implemented and verified offline; not deployed)
- Date: 2026-12-22

## Context

Recruiters and stakeholders should be able to use the product without an account. The private instance has one owner, an API that trusts its network, and connections to Azure data and a paid agent. Opening it to anonymous visitors, even partly, would put all of that behind a single check.

## Decision

1. The same images run a second profile, `CORTEX_PUBLIC_DEMO=1` on the API and `CORTEX_WEB_PUBLIC_DEMO=1` on the gateway, in a separate Container Apps environment. Private settings and the public profile cannot be combined: either process refuses to start.
2. The API has one list of permitted operations. Everything else is refused before it reaches a route, so a route added later is closed until someone lists it.
3. The gateway forwards only to an API that identifies itself as public. A public gateway pointed at a private API serves nothing.
4. All visitors read one database that is built at startup and opened read-only. The first change gives a visitor a private copy, chosen by an unguessable cookie. Resetting forgets the copy.
5. No model runs. Aion's screens show the evidence calculated by the server and a fixed, labelled example reply.
6. Limits and copies live in the process, so each demonstration app runs exactly one replica. That also caps the cost. Visitors who changed nothing share calculated answers.

## Alternatives

- A guest role on the private instance: rejected, one mistake would expose private data.
- Read-only for everyone: rejected, visitors could not try an investigation or an approval, which is the point of the product.
- Rows per visitor in one database: rejected, isolation would depend on every query being right.
- A static site or recorded video: rejected, it would not demonstrate the product.
- Live agent with a budget: deferred. The requirements are in `docs/integrations/PUBLIC_DEMO_DEPLOYMENT.md`.

## Consequences

New product features are missing from the demonstration until their operations are listed. A restart loses all visitor work, which is intended. More traffic than one replica can serve is refused, not scaled.
