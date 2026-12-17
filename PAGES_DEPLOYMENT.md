# GitHub Pages Deployment

## Current state

- Static showcase source: docs/index.html.
- Root entry point: index.html, which redirects to the showcase.
- Static diagrams: assets/diagrams/.
- Expected public URL: https://zopair.github.io/NEXVITA/
- Last checked repository metadata: has_pages=false. Publication is therefore **NOT CONFIRMED**.

The repository content and static site are prepared. The GitHub Pages repository setting is an owner-level setting and is not writable through the connected repository-content operation used for this change.

## One-time repository setting

In GitHub:

1. Open **zopair/NEXVITA → Settings → Pages**.
2. Under **Build and deployment**, select **Deploy from a branch**.
3. Select branch **main** and folder **/(root)**.
4. Save the setting.
5. Wait for GitHub Pages to complete the deployment.
6. Open https://zopair.github.io/NEXVITA/ and verify the homepage, diagrams, resource links, and mobile layout.

The root index.html forwards visitors to docs/index.html. The showcase references the canonical root-level assets/diagrams/ files.

## Publication acceptance

Do not mark the site live until:
- GitHub repository metadata reports Pages enabled;
- a successful Pages deployment is visible in the Actions/Pages interface;
- the expected URL returns the page over HTTPS;
- all three diagrams load;
- internal and external resource links resolve.

No paid hosting or third-party runtime service is required.
