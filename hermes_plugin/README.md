# Direct Hermes RZD plugin

Read-only public schedule/availability searches, no SSH bridge or booking. Install the contents of this directory as a Hermes profile plugin. `RZD_CA_FILE` is optional, and if needed must point to a CA certificate obtained through a trusted official source. This config affects only the individual HTTPS requests to the RZD API; normal hostname and certificate verification stay enabled. Do not change global certificate trust or bypass a denied request.
