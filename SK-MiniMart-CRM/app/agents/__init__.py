"""Agent team.

Main agent (orchestrator.py) receives every event and hands work to one sub agent at a time:
  Lead agent      -> lead_agent.py      (duplicate check, scoring, MQL/SQL)
  Reach-out agent -> reachout_agent.py  (email + WhatsApp replies, consent check)
  Meeting agent   -> meeting_agent.py   (free slot, invite, reminders)
  Voice agent     -> voice_agent.py     (talks on calls, writes summary)
  Deal agent      -> deal_agent.py      (opportunity, discount guard)
  Journey agent   -> journey_agent.py   (Marketing Cloud style multi-step journeys)
Sub agents never call each other; they return to the Main agent, which logs each handover.
"""
