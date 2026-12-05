# Functions and contracts


A **function** is reusable code with typed arguments and a declared return
contract.

Function implementations are independent from spec's logical function templates. This makes it possible to keep the spec untouched while changing the implementation in the background.

## Function dataframe signature

The number of dataframes that the implementation takes as arguments and returns is validated against spec.

This validates the function interface. Counts do not describe the data or schema and cannot tell what the function does.

| Dataframes in | Dataframes out | Signature | Use case
| --- | --- | --- | --- |
| 0 | 1 | `0 → 1` | Read or generate data
| 1 | 1 | `1 → 1` | Transform a single dataframe, add calculated columns.
| 1 | 0 | `1 → 0` | Write results, log or error checking.
| 2 | 1 | `2 → 1` | Merge dataframes to target profile. Union two dataframes to conform to third.
| ? | ? | `? → ?` | Bypass siganture check to use legacy data workflows.

Each signature shows the number of dataframe inputs and outputs. The explorer
uses one table icon per dataframe and an arrow between the input and output
counts. When the signature is not known, both counts are `?`.

Dataframe counts visualized:

<div class="concepts-visual">
  <div class="cv-contracts" role="group" aria-label="Function contracts by dataframe inputs and outputs">
    <div class="cv-contract">
      <span class="cv-tag">0&#8594;1</span>
      <div class="cv-contract-flow"><div class="cv-slots"><span class="cv-slot cv-slot-empty">no input</span></div><b aria-hidden="true">&#8594;</b><div class="cv-fn">function</div><b aria-hidden="true">&#8594;</b><div class="cv-slots"><span class="cv-slot">dataframe</span></div></div>
      <p>Zero dataframe inputs and one dataframe output.</p>
    </div>
    <div class="cv-contract">
      <span class="cv-tag">1&#8594;1</span>
      <div class="cv-contract-flow"><div class="cv-slots"><span class="cv-slot">dataframe</span></div><b aria-hidden="true">&#8594;</b><div class="cv-fn">function</div><b aria-hidden="true">&#8594;</b><div class="cv-slots"><span class="cv-slot">dataframe</span></div></div>
      <p>One dataframe input and one dataframe output.</p>
    </div>
    <div class="cv-contract">
      <span class="cv-tag">1&#8594;0</span>
      <div class="cv-contract-flow"><div class="cv-slots"><span class="cv-slot">dataframe</span></div><b aria-hidden="true">&#8594;</b><div class="cv-fn">function</div><b aria-hidden="true">&#8594;</b><div class="cv-slots"><span class="cv-slot cv-slot-empty">no output</span></div></div>
      <p>One dataframe input and no dataframe output.</p>
    </div>
    <div class="cv-contract">
      <span class="cv-tag">x&#8594;x</span>
      <div class="cv-contract-flow"><div class="cv-slots"><span class="cv-slot cv-slot-empty">unknown input</span></div><b aria-hidden="true">&#8594;</b><div class="cv-fn">function</div><b aria-hidden="true">&#8594;</b><div class="cv-slots"><span class="cv-slot cv-slot-empty">unknown output</span></div></div>
      <p>The dataframe input and output counts are unknown.</p>
    </div>
    <div class="cv-contract">
      <span class="cv-tag">2&#8594;1</span>
      <div class="cv-contract-flow"><div class="cv-slots"><span class="cv-slot">dataframe</span><span class="cv-slot">dataframe</span></div><b aria-hidden="true">&#8594;</b><div class="cv-fn">function</div><b aria-hidden="true">&#8594;</b><div class="cv-slots"><span class="cv-slot">dataframe</span></div></div>
      <p>Two dataframe inputs and one dataframe output.</p>
    </div>
  </div>
</div>

## Other arguments

Functions might have any additional arguments. Spec validation checks declared
argument names and types. Binding inspection additionally compares these
declarations with implementation parameters and annotations.
