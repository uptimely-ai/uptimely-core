# Architecture overview

Uptimely separates project files, command coordination, build, and execution.
This diagram shows how the parts work together:

<div class="concepts-visual architecture-visual" role="group" aria-label="Uptimely architecture flow">
  <div class="av-journey">
    <section class="av-phase" aria-labelledby="architecture-build">
      <h3 id="architecture-build">Build</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">PROJECT DIRECTORY</span>
          <strong>Config, Spec, Python source</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely build</strong>
          <span>Loads project config and starts the build</span>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">BUILD</span>
          <strong>Validate, inspect, compile</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">OUTPUT</span>
          <strong>Build bundle</strong>
          <span>Spec, plan, inspection, source, runtime</span>
        </div>
      </div>
    </section>
    <section class="av-phase" aria-labelledby="architecture-run">
      <h3 id="architecture-run">Run</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Build bundle and runtime config</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely run</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">ENGINE</span>
          <strong>Execute the plan</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">OUTPUT</span>
          <strong>Run results</strong>
        </div>
      </div>
    </section>
    <section class="av-phase" aria-labelledby="architecture-test">
      <h3 id="architecture-test">Test</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Build bundle and test cases</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely test</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">TEST RUNNER</span>
          <strong>Check operator cases</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">OUTPUT</span>
          <strong>Test report</strong>
        </div>
      </div>
    </section>
    <section class="av-phase" aria-labelledby="architecture-explore">
      <h3 id="architecture-explore">Explore</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Build artifacts and run results</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">EXPLORER</span>
          <strong>Browse analytics</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">VIEWS</span>
          <strong>Profiles, lineage, previews</strong>
        </div>
      </div>
    </section>
  </div>
</div>

The **project directory** is the files and configuration for one analytics
project. The **application** is the component that loads that configuration and
coordinates commands. Learn more about the [project layer](project.md) and
[application layer](application.md).

The [Spec](spec.md) describes the analytics, and Python functions implement
them. The [build](build.md) packages them into a bundle. The [Engine](engine.md)
executes its plan, while the [Explorer](explorer.md) presents the build artifacts
and run results.
