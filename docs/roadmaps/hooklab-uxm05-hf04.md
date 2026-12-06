# UX-M05-HF04 — rail allocation and M04 acquisition readiness

Base: PR #46 `e3e3d3e014d06335c0903ac5d9d91c9d12cfa9c6`, tree `d2934b72c959e38554df18f475ef7eac65f0e442`.

- Run 47542598928, landscape job 145745385214: navigation item 201 measured 76 px against 96 px minimum. Material 1.13.0 passes the menu width measure spec to children but lays them out at full menu width. Set the shared menu parent width to MATCH_PARENT using public layout parameters before measurement and reassert after layout. Keep 230 dp rail allocation, actual accessibility assertions and native routes.
- Run 47542598924, artifact 15942048697: M04 failed at MEASURE_ABOUT_OPEN. Root cause not proven. Observe focused enabled attached tab with stable geometry and Espresso 90% visibility before timed action. No timed action retries. Keep exact historical acquisition, 22 operations, 66 samples, caps and signatures; derive a distinct current probe.
- Fresh hosted Android lint/compilation, full adaptive matrix, acquisition and CI24 remain pending; no physical, release or visual acceptance claim.
