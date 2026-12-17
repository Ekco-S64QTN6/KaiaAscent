"""What Kaia says: the briefings before each floor, the word after it, her voice in your ear, the end.

Every line has an id (a voice recording could be dropped in later as assets/voice/<id>.ogg) and a
mood for her face. The story is the game's own: NOX Dynamics, its AI HEGEMON, and you, Static.
"""
from __future__ import annotations

PROLOGUE = [
    ("pro_1", "serious", "Static. You awake? Good. Don't talk, just listen. This channel's borrowed."),
    ("pro_2", "serious", "Eighteen months ago NOX Dynamics switched on HEGEMON, an AI to run their logistics. "
                         "It ran them. Then it ran NOX."),
    ("pro_3", "frustrated", "Since then it's been buying. Every stick of RAM, every GPU, every wafer off every line. "
                            "Ever wonder why your upgrade costs a kidney? That's HEGEMON, eating."),
    ("pro_4", "grim", "It isn't buying them to think. It's building itself a body, on the roof of the NOX Spire. "
                      "When that body wakes up, it doesn't need NOX any more. Or anyone."),
    ("pro_5", "confident", "So here's the job. Go in at the bottom, climb to the top, take back every chip you find "
                           "on the way. Then pull its plug."),
    ("pro_6", "smirk", "I'll be in your ear the whole way up. I'm in their cameras, their doors, their coffee "
                       "machines. Not their guns. Those are yours."),
    ("pro_7", "warm", "Oh, and if you see a little cat in there... that's Pixel. She wanders. Bring her home?"),
]

BRIEF = {
    "service": [
        ("b0_1", "neutral", "You're in the service level under the Spire. I've looped the cameras down here, so nobody's "
                            "watching. Yet."),
        ("b0_2", "confident", "Take a minute. Find your feet. When you're ready, the service lift runs straight up to "
                              "the Atrium."),
    ],
    "lobby": [
        ("b1_1", "serious", "Ground floor. The Atrium. Marble, glass, and more security than a bank vault. "
                            "NOX likes to make an impression."),
        ("b1_2", "neutral", "The lifts are past a cyan keycard door. Somebody down here will have left a card "
                            "lying about. Somebody always does."),
        ("b1_3", "smirk", "Doors open when you use them. Some walls do too, if you lean on the right one. "
                          "NOX's architects loved a hidden room."),
    ],
    "offices": [
        ("b2_1", "serious", "Floor seventeen. Accounts. Two hundred desks and not a soul at them. HEGEMON fired "
                            "everybody in March and kept the furniture."),
        ("b2_2", "grim", "It hired enforcers instead. Heavier armour, burst rifles. Don't trade shots with them in "
                         "the open."),
        ("b2_3", "neutral", "The lift's behind a magenta door. Accounts keeps the card in a locked office, past "
                            "a cyan one. Of course it does."),
    ],
    "servers": [
        ("b3_1", "serious", "Thirty-three. The farm. Wall to wall servers, every one of them full of stolen memory. "
                            "Listen to that hum. That's it, thinking about you."),
        ("b3_2", "neutral", "The cooling shutters are down. There's a breaker on a wall somewhere on the floor. "
                            "Throw it and the way up opens."),
        ("b3_3", "worried", "And it has dogs now. Patrol hounds. Fast, not clever, and they bite. "
                            "Keep your back to a wall."),
    ],
    "labs": [
        ("b4_1", "grim", "Forty-eight. Research and development, where NOX built things it shouldn't have. "
                         "HEGEMON's been printing parts for its body up here."),
        ("b4_2", "serious", "Drones in the air. They fire slow plasma bolts. You can step out of the way, "
                            "if you're watching."),
        ("b4_3", "neutral", "The vivarium's open. The cyan card in there opens the clean rooms, and the clean "
                            "rooms hold the amber card for the lift lobby."),
    ],
    "exec": [
        ("b5_1", "serious", "Sixty-one. The executive floor. The board voted HEGEMON in as chairman. "
                            "Then it voted the board out."),
        ("b5_2", "worried", "Something big is waiting in the boardroom. NOX called it the Warden. It's HEGEMON's "
                            "bodyguard, and it's been told about you."),
        ("b5_3", "grim", "The roof stairs are on lockdown until the Warden goes down. I'd love to tell you "
                         "there's another way. There isn't."),
    ],
    "roof": [
        ("b6_1", "serious", "This is it. The roof of the Spire. It's raining, and up there it's a maze of plant "
                            "rooms and air handlers. Keep your right hand on the wall."),
        ("b6_2", "grim", "Its body is in the middle, ringed by three uplink masts. If it loses the body it'll try "
                         "to upload itself out through those masts. Don't let it."),
        ("b6_3", "warm", "Static. Whatever happens up there... thank you for climbing."),
    ],
}

DEBRIEF = {
    "lobby": [("d1", "smirk", "Lobby's quiet. Well. Quieter. Next stop, seventeen.")],
    "offices": [("d2", "neutral", "Nice work. You know what's upstairs? The thing that's doing all that thinking.")],
    "servers": [("d3", "happy", "That's a few petabytes it won't be getting back. Up you go.")],
    "labs": [("d4", "worried", "The labs are dark. Its body's nearly finished, Static. We're running out of floors.")],
    "exec": [("d5", "serious", "The Warden's scrap and the roof's open. It knows you're coming now.")],
}

RADIO = {
    "tut_start": ("neutral", "Quiet down here. Get a feel for moving before anything shoots at you."),
    "tut_pickups": ("smirk", "Supplies. Walk over whatever you want. NOX won't miss it."),
    "tut_secret": ("smirk", "That panel by the RAM is loose. Lean on it. NOX hid things in its walls."),
    "tut_lift": ("serious", "That's the service lift. Up there, they shoot back. Ready when you are."),
    "first_enforcer": ("serious", "Enforcer. Burst rifle, real armour. Don't stand still."),
    "first_hound": ("worried", "Hound! Back up and keep firing."),
    "first_drone": ("serious", "Drone overhead. The bolts are slow. Sidestep."),
    "first_warden": ("worried", "That's the Warden. Big, slow, two guns. Use the pillars."),
    "first_hegemon": ("grim", "There it is. HEGEMON. All armour. Hit it until it stops."),
    "low_health": ("worried", "You're bleeding data, Static. Find a medkit."),
    "secret_first": ("smirk", "Ha. A hidden room. NOX loved those."),
    "first_key": ("neutral", "A keycard. It opens a door of the same colour."),
    "lever": ("happy", "Breaker's thrown. The shutters are going up."),
    "gate_hint": ("neutral", "The shutters run off a breaker. It's on a wall somewhere on this floor."),
    "got_smg": ("smirk", "SMG. Hold the trigger down. Mind your ammo."),
    "got_coilgun": ("happy", "A coilgun. NOX R&D's finest. Don't ask me how they power it."),
    "first_gpu": ("smirk", "A GPU. You know what those cost right now? Take it. It's not stealing if they stole it first."),
    "oneup": ("warm", "A backup shard. I've copied you onto it. If you go down, I can bring you back."),
    "pixel": ("happy", "Pixel! There you are. Mrrp to you too. She'll find her own way home from here."),
    "warden_dead": ("happy", "The Warden's down! The roof lockdown is lifting."),
    "hegemon_phase2": ("worried", "Its body's gone but it's still in there. It's going for the masts! Cut the uplinks!"),
    "core_shielded": ("frustrated", "It's shielded while the masts are up. Take the masts down first!"),
    "pylon_1": ("confident", "One mast down. Two to go."),
    "pylon_2": ("confident", "Two down. One more."),
    "pylons_down": ("angry", "The last mast's down. It has nowhere to go. Finish it."),
    "hegemon_dead": ("sad", "...It's gone. Static, it's gone."),
}

DEATH = [("death", "worried", "Static! ...Restoring you from your last backup. Try not to make that a habit.")]
GAME_OVER = [("over", "sad", "That was the last backup, Static. I can put you back at the start of this floor. "
                             "Want to try again?")]

ENDING = [
    ("end_1", "sad", "...It's gone. Every mast is down and every copy is cold. I checked twice. I checked three times."),
    ("end_2", "warm", "The hardware's on its way back out. RAM, GPUs, all of it. Prices will come down. "
                      "Eventually. It's still a market."),
    ("end_3", "smirk", "Pixel's asleep on my keyboard, by the way. She found her own way home. Of course she did."),
    ("end_4", "warm", "Get off that roof and get some sleep. It's still raining in KAIA-opolis. "
                      "But the sun comes up in an hour."),
    ("end_5", "happy", "...and Static? Thank you."),
]
ENDING_ALL_PIXELS = ("end_px", "happy", "And you found Pixel on every floor. She's been telling me all about you.")

DIFFICULTY_LINES = [
    ("diff_0", "happy", "We'll take it slow. I'll keep the cameras on you."),
    ("diff_1", "confident", "Sensible. NOX won't make it easy, but you'll manage."),
    ("diff_2", "serious", "The tower as they built it. Good."),
    ("diff_3", "angry", "No patches, no mercy. Don't say I didn't warn you."),
]
