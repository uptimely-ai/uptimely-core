# Dimensions, resolutions and grain

## Dimension

A **dimension** describes an observation axis. In data center cooling pump measurement data, the pump and time would be dimensions.

## Resolution


Dimensions consist of one or more resolutions. For example, a time dimension can have timestamp, hour, and day resolutions.

If there are more than one resolutions, they form a hierarchy. For example day > hour > timestamp.

The resolutions are used as identifiers in Uptimely framework.

## Grain

Grain is a combination of resolutions that describe a profile in Uptimely. Grain can only contain one resolution per dimension.

Resolutions that define granularity are each called identifiers. Resolutions that point to other profile are known as relations. Together identifiers and relations are called keys.

Below grain is pump & time.

Pump<br>(identifier key) | Pump category<br>(relation key) | Time<br>(identifier key) | Cooling rate<br>(feature)
--- | --- | --- | ---
PUMP 1 | Big pumps | 12:48:51 | 0.31
PUMP 2 | Small pumps | 12:48:30 | 0.23

## Visualization of grain, dimension and resolution

Below is visualization of grain with machine and time dimension. This combination could be described simply as "machine telemetry".

There could be another profile with grain using machine series and time on day resolution. That could be described as "machine series daily summary".

<div class="concepts-visual">
  <div class="cv-grain-hierarchies">
    <section class="cv-grain-dimension" aria-label="Cooling pump dimension">
      <span class="cv-tag">Machine dimension</span>
      <ul class="cv-res-tree" aria-label="Resolution hierarchy">
        <li>
          <div class="cv-res-card"><strong>machine_category</strong><span>machine_category_id</span></div>
          <ul class="cv-res-children">
            <li>
              <div class="cv-res-card"><strong>machine_series</strong><span>machine_series_id</span></div>
              <ul class="cv-res-children">
                <li><div class="cv-res-card cv-res-selected"><strong>machine</strong><span>pump_id / P-01</span></div></li>
              </ul>
            </li>
          </ul>
        </li>
      </ul>
    </section>
    <section class="cv-grain-dimension" aria-label="Time dimension">
      <span class="cv-tag">Time dimension</span>
      <ul class="cv-res-tree" aria-label="Resolution hierarchy">
        <li>
          <div class="cv-res-card"><strong>day</strong><span>day</span></div>
          <ul class="cv-res-children">
            <li>
              <div class="cv-res-card"><strong>hour</strong><span>hour</span></div>
              <ul class="cv-res-children">
                <li>
                  <div class="cv-res-card"><strong>minute</strong><span>minute</span></div>
                  <ul class="cv-res-children">
                    <li><div class="cv-res-card cv-res-selected"><strong>timestamp</strong><span>timestamp / 09:00</span></div></li>
                  </ul>
                </li>
              </ul>
            </li>
          </ul>
        </li>
      </ul>
    </section>
  </div>
  <p class="cv-detail">Highlighted resolutions form the grain of the telemetry profile below: one cooling pump at one timestamp.</p>
</div>

## Grain uniqueness across profiles

Many profiles could have same grain. Profiles also have unique set of features and specific row scope, so grain is not only identifying characteristic.
