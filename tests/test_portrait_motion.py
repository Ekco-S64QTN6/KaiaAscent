"""Exercise the NumPy version of the desktop portrait without opening a window."""
import numpy as np

from kaia_ascent.gfx.portrait import Animator, Portrait, Spring


def test_closure_masks_both_eyes_even_during_a_glance():
    face = Portrait(300, 290)
    pose = Animator(8).update(0)
    for lid in (0.0, 1.0):
        pair = [face.render(dict(pose, gazeX=x, lidR=lid, lidL=lid), 0) for x in (-1, 1)]
        delta = np.abs(pair[0] - pair[1])[..., 0]
        for eye in np.hsplit(delta, 2):
            if not lid:
                assert eye.max() > 0.1
            else:
                assert eye.max() < 0.02


def test_speech_rounds_and_spreads_without_moving_the_whole_face():
    face = Portrait(300, 290)
    pose = Animator(8).update(0)
    o, e = (face.render(dict(pose, mouthOpen=0.42, round=r, spread=1-r), 0) for r in (1, 0))
    assert np.isfinite([o, e]).all()
    assert o[..., 2].sum() < e[..., 2].sum() * 0.85
    np.testing.assert_allclose(o[:100], e[:100], atol=1e-4)


def test_blink_gap_and_glance_interpolation():
    actor = Animator(3)
    actor.blink_start = 0
    actor.blink_double = True
    assert actor.update(.1)["lidR"] == 1
    for _ in range(3):
        actor.update(.08)
    assert actor.update(.01)["lidL"] < .1
    actor.look_at(1)
    assert 0 < actor.update(.02)["gazeX"] < .3


def test_spring_motion_is_independent_of_frame_size():
    fast, slow = Spring(), Spring()
    fast.t = slow.t = 1
    slow.step(30, 0.1)
    for _ in range(6):
        fast.step(30, 1 / 60)
    np.testing.assert_allclose([slow.x, slow.v], [fast.x, fast.v])


def test_gestures_reach_the_render_and_relax_before_dialogue():
    portrait = Portrait(240, 240)
    actor = Animator(4)
    actor.react("twitch")
    s = actor.update(.1)
    assert s["twitch"] > .9
    twitch = portrait.render(s, 0) - portrait.render(dict(s, twitch=0), 0)
    assert np.max(np.abs(twitch[..., 0])) > .05
    np.testing.assert_allclose(twitch[:50], 0, atol=1e-5)
    for _ in range(9):
        actor.update(.1)
    actor.react("wink")
    for _ in range(3):
        s = actor.update(.1)
    assert s["lidR"] == 1 and s["lidL"] < .2
    for _ in range(11):
        actor.update(.1)
    actor.react("yawn")
    for _ in range(15):
        s = actor.update(.1)
    assert s["mouthOpen"] > .85 and s["lidL"] == s["lidR"] == 1
    actor.speak_char((0, 0, 0))
    actor.update(.1)
    assert actor.update(.1)["mouthOpen"] < .01
    assert actor.gesture is None


def test_codec_waits_until_a_line_finishes_before_a_follow_up_wink():
    from kaia_ascent.ui.codec import Codec

    scene = Codec([("silent", "smirk", "Hold on. " * 18)], seed=12)
    for _ in range(26):
        scene.update(.1)
    assert scene.typing() and scene.anim.gesture is None
    scene.next()
    for _ in range(21):
        scene.update(.1)
    assert scene.anim.gesture[0] == "wink"
    assert scene.state["lidR"] == 1
    for _ in range(24):
        scene.update(.1)
    assert scene.anim.gesture is None
