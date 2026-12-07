---
spec_version: "1.0"
doc_id: EX-GW-SSS
title: Fictional Gateway System Specification
version: 0.1.0
status: draft
---

# Gateway System Specification

## Scope and context

This fictional gateway receives sensor messages and supplies data and
connection alerts to an operator. It does not control physical equipment.
All needs, interfaces, thresholds, and scenarios below are illustrative.

## Source needs and external interfaces

Actor: [@Gateway]
  Kind: system
  Gateway receiving sensor messages and delivering them to an operator.

[SOURCE-01] Entity: Stakeholder need for timely updates
  Kind: external-ref
  Fictional need for timely operator data.

[SOURCE-02] Entity: Stakeholder need for valid data
  Kind: external-ref
  Fictional need to prevent invalid messages reaching the operator.

[SOURCE-03] Entity: Stakeholder need for connection alerts
  Kind: external-ref
  Fictional need to report a detected loss of the sensor connection.

[IF-01] Entity: Operator data interface
  Kind: interface
  The endpoint receiving the gateway's forwarded sensor messages.

[IF-02] Entity: Operator alert interface
  Kind: interface
  The endpoint receiving gateway connection alerts.

[IF-03] Entity: Sensor input interface
  Kind: interface
  The boundary at which the gateway receives sensor messages.

Define: [[Valid Sensor Message]]
  Exactly two unsigned 8-bit bytes whose numeric values sum to 255.

## Operating modes

[MODE-01] State: Gateway operating mode
  Subject: [@Gateway]
  Initial: Active
  Transitions:
    - Active -> Degraded | On: Sensor link loss detected | By: [@Gateway]
    - Degraded -> Active | On: Sensor link restored | By: [@Gateway]

## System requirements

[REQ-01] Rule: [@Gateway] MUST deliver each [[Valid Sensor Message]] to [#IF-01]
  within 500 ms after completely receiving it.
  When: [#MODE-01] is Active
  Cites: [#SOURCE-01]

[REQ-02] Rule: [@Gateway] MUST NOT deliver a message that is not a
  [[Valid Sensor Message]] to [#IF-01].
  Cites: [#SOURCE-02]

[REQ-03] Rule: [@Gateway] MUST deliver a sensor-link-loss alert to [#IF-02]
  within 1 second after detecting loss of the sensor link.
  Cites: [#SOURCE-03]

[OPEN-01] Open: Agree the peak input rate and clock uncertainty for testing [#REQ-01].

[OPEN-02] Open: Specify how sensor-link loss is detected for [#REQ-03].

## Qualification plan

The scenarios below are planned tests, not test results. Instrumentation,
workload, observation periods, and real system evidence remain to be agreed.

| Requirement | Method | Planned scenarios | Evidence |
| :--- | :--- | :--- | :--- |
| [#REQ-01] | Instrumented timing test | [#CHK-01], [#CHK-02] | Not run |
| [#REQ-02] | Functional test | [#CHK-03] | Not run |
| [#REQ-03] | Instrumented timing test | [#CHK-04], [#CHK-05] | Not run |

[CHK-01] Check: Delivery at the limit
  Verifies: [#REQ-01]
  Given [@Gateway] is Active and completely receives the bytes 20 and 235
  When [#IF-01] receives the complete message 500 ms later
  Then [#REQ-01] is satisfied

[CHK-02] Check: Delivery beyond the limit
  Verifies: [#REQ-01]
  Given [@Gateway] is Active and completely receives the bytes 20 and 235
  When [#IF-01] receives the complete message 501 ms later
  Then [#REQ-01] is violated

[CHK-03] Check: Invalid message is not delivered
  Verifies: [#REQ-02]
  Given [@Gateway] receives the bytes 20 and 234
  When the message has been processed
  Then [#IF-01] has received no copy of that message

[CHK-04] Check: Connection alert at the limit
  Verifies: [#REQ-03]
  Given [@Gateway] detects loss of the sensor link
  When [#IF-02] receives the alert 1 second after detection
  Then [#REQ-03] is satisfied

[CHK-05] Check: Connection alert beyond the limit
  Verifies: [#REQ-03]
  Given [@Gateway] detects loss of the sensor link
  When [#IF-02] receives the alert 1.001 seconds after detection
  Then [#REQ-03] is violated
