# Camera brief — hardest shot: "escape" (2.6-6.8 s)

START: Cut from the rim shot. Ash at (-3.4, 0, 1.6), just starting to sprint
(clock profile ramps 2.6->3.3 s). Camera low at hero_pos - heading*1.4 + (0, 2.1, 4.7),
looking at hero + up*1.35 + heading*1.2, FOV 56.

FOLLOW: Ash along heading (sin .93, 0, cos .93), speed up to 3.26 u/s
(stride 1.05 x cadence 3.1), braking 6.1->7.0 s. Camera keys are generated from
hero_pos(t) at 2.6 / 3.4 / 4.2 / 5.0 / 5.8 / 6.8 s, so the framing tracks the run.
rush=(3.4, 5.9) gives the sprint its motion-blur samples.

KEY MOMENTS
- "RUN!" (3.7 s): mid-stride, Sol ahead waving (wave 3.0-4.4 s), boulders bouncing
  down the cone behind (z -30 -> -6).
- "coming down!" (5.3-5.7 s): last boulders land, small flash, thump cue at 5.25 s.
- "running!" (7.0 s): Ash brakes into the safe shot, turns to camera, waves 7.3-9.0 s.

END FRAME: Ash stopped at hero_pos(9) (~(5.9, 0, 8.5)), waving, volcano smoking
behind him over his shoulder.

Visible test: in the sheet, the escape frames show Ash mid-run with the erupting
cone behind him and boulders on the slope — never a plain flat run.
