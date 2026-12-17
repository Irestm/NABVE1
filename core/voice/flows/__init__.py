"""Voice scenarios — everything that happens between "the text of a command
is known" and "the reply has been spoken". core/voice/pipeline.py owns the
microphone loop itself (wake word, pause, recording a command); each module
here owns one scenario and talks to the user only through
core/voice/flows/turn.py's VoiceTurn."""
