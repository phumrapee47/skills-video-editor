# Directing products in use

Start with a real use case. Write who, where, what changes, and what the viewer should do next. Identify the exact SKU and evidence for each claim. Keep unverified specifications out of copy. Confirm that the demo actually exists on that model. Use a separate demo per model.

Run from the skill directory.

    python -I scripts/ad_pipeline.py direct work --brief-file examples/location.json

Read work/direction.json before building. Times are zero-based frames with exclusive ends. Choose the shot length and music together. This command plans custom scenes separately from the existing packaged-product renderer. It does not build a room, verify sources or render a video. For another setting provide a complete scene object with location, props, light and ambience. Always override a mismatched inferred setting.

1. Block out a support surface and scale reference. Start wide enough to identify the product without text. Model contact points, bevels, grounding shadows and realistic materials. Match room light to the product. Check clearances across the entire motion.
2. Keep the base fixed. Animate a hinge around its real pivot. Separate the establishing move from a locked demo. Place a named Empty at each feature and parent it to the moving part. Use projected anchor pixels for leader lines, allowing for any crop or resize. Inspect occlusion, safe zones and Thai/Latin glyphs in the actual export.
3. For each uninterrupted shot run the following on a trusted scene with the shot frame range set.

       blender -b shot.blend --python-exit-code 1 -P scripts/ad_motion.py -- Base Hinge motion.json --locked

   Omit --locked for deliberate camera moves. The script checks world transform drift, origin visibility and abrupt changes in screen velocity. Default tolerance is 1.5 pixels of locked drift or 1.5 pixels/frame² for acceleration. Adjust with --tolerance. Samples use Blender frame numbers and top-left pixels. Check the full silhouette and text manually. An origin can be visible while a lid is cropped.
4. Place ambience under the wide shot, a restrained cue at each physical event and a short brand resolve. Respect the music and speech rules. Measure onsets from the rendered stems on the edit timeline. Pass a JSON list of global frame numbers in shot order, e.g. [0,160,280,360] for the example.

       python -I scripts/ad_pipeline.py direct work --brief-file examples/location.json --cues cues.json

   Exit 1 means offsets over one frame. Apply the signed move_audio_frames to the corresponding cue (negative means earlier), export again and remeasure. Never use planned values as measured evidence.
5. Run scripts/qa_check.py on the export with --sheet and --json. Inspect transitions and the frames around every first_faults entry. Fix the source camera, pivot, copy or timing and rerender only the affected shots. Repeat checks on the new export. Report unresolved problems and skipped checks. Preserve existing approval gates.
