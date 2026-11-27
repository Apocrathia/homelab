# filter_plugins

`touchkio_encrypt(password, machine_id)`: renders the MQTT password into
the encrypted Arguments.json format TouchKio requires (scrypt machine-id
key, AES-256-CBC, base64(iv:ciphertext); deterministic IV for idempotent
applies). See `touchkio_encrypt.py` for the format contract.
