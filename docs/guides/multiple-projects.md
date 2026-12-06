
# Organizing analytics projects

## Start with a single standalone project

Keep the organization's full analytical system in a single project and
repository. This is simple to start with and keeps analytics easy to find and
access. It can scale far, but may eventually need to be split into multiple
projects.

## Multiple independent projects

### Full isolation

Keep multiple Uptimely projects fully independent. Each project owns its
specification, build, and runtime configuration. In a monorepo, projects share
a repository while remaining isolated. In a multirepo layout, each project has
its own repository.

<div class="project-layouts" role="img" aria-label="Monorepo and multirepo project layouts">
  <section class="project-layout" aria-label="Monorepo: one repository contains both projects">
    <h4>Monorepo</h4>
    <div class="repo-box">
      <span class="repo-label">Repository</span>
      <div class="project-boxes"><span>Project A</span><span>Project B</span></div>
    </div>
  </section>
  <section class="project-layout" aria-label="Multirepo: each project has its own repository">
    <h4>Multirepo</h4>
    <div class="repo-boxes">
      <div class="repo-box">
        <span class="repo-label">Repository A</span>
        <div class="project-boxes project-boxes-single"><span>Project A</span></div>
      </div>
      <div class="repo-box">
        <span class="repo-label">Repository B</span>
        <div class="project-boxes project-boxes-single"><span>Project B</span></div>
      </div>
    </div>
  </section>
</div>

For a small number of projects, keeping them fully independent makes the setup simple.

Some amount of code repetition across independent projects is acceptable. When the organization grows, share reusable Python functions through packages.

### Consolidating artifacts

In this approach builds from multiple independent projects are combined in deployment.
If needed, the master project can combine build artifacts such as Specs,
plans, or inspection data in a centralized database.

Each project can build and publish its own artifacts.

<div class="project-flow" role="img" aria-label="Projects publish builds to shared artifact storage">
  <section class="project-box"><h4>Project A</h4><div class="calculation-box">Build A</div></section>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-box">Shared artifact storage</div>
  <b aria-hidden="true">&#8594;</b>
  <section class="project-box"><h4>Project B</h4><div class="calculation-box">Build B</div></section>
</div>

Alternatively, the deployment pipeline can build artifacts on behalf of projects
that grant it repository access.

<div class="project-flow" role="img" aria-label="Deployment pipeline builds artifacts on behalf of projects">
  <section class="project-box"><h4>Deployment</h4></section>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-boxes">
    <section class="project-box"><h4>Project A</h4><div class="calculation-box">Build A</div></section>
    <section class="project-box"><h4>Project B</h4><div class="calculation-box">Build B</div></section>
  </div>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-box">Shared artifact storage</div>
</div>

At the moment Uptimely does not provide tooling to consolidate multiple projects, so this part is user's responsibility.
