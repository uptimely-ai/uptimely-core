# Application {#app}

The **application layer** is the high-level entry point for operating on one
project. It loads configuration, composes build or execution components, and
coordinates requested operations. Commands such as `uptimely build`,
`uptimely run`, and `uptimely test` use this layer.

Application is something similar than `session` or `context` in other frameworks.

For CLI commands, user does not need to care about application. For Python API usage, it an entrypoint for the common operations.

## Config

The main application configuration is stored in `uptimely.toml`.

The main settings can be overriden by custom config files. Typical setup is to have `development`, `qa` and `production` configs separately. But configs can also override settings for focused debugging.

Finally, some settings can be overriden by cli arguments or python class attributes.

Read details and example from guides section.

## Application responsibilities

The CLI dispatches each command to the application layer, which applies project
configuration and coordinates the requested operation.

<div class="concepts-visual architecture-visual">
  <div class="av-journey">
    <section class="av-phase" aria-labelledby="av-build">
      <h3 id="av-build">Build</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Spec and Python source</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely build</strong>
          <span>Build project</span>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-definition">
          <span class="av-node-label">OUTPUTS</span>
          <strong>Build bundle</strong>
        </div>
      </div>
    </section>
    <section class="av-phase" aria-labelledby="av-run">
      <h3 id="av-run">Run</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Build bundle and configuration</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely run</strong>
          <span>Run workflow</span>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">OUTPUTS</span>
          <strong>Results and run snapshot</strong>
        </div>
      </div>
    </section>
    <section class="av-phase" aria-labelledby="av-test">
      <h3 id="av-test">Test</h3>
      <div class="av-flow">
        <div class="av-node av-definition">
          <span class="av-node-label">INPUTS</span>
          <strong>Build bundle and test cases</strong>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-operator">
          <span class="av-node-label">CLI &rarr; APPLICATION</span>
          <strong>uptimely test</strong>
          <span>Test operators</span>
        </div>
        <div class="av-connector" aria-hidden="true">&#8594;</div>
        <div class="av-node av-result">
          <span class="av-node-label">OUTPUTS</span>
          <strong>Test report</strong>
        </div>
      </div>
    </section>
  </div>
</div>
