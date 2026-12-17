# REST Web Services package

**Official documentation:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-rest-web-service

## Documented actions

- Delete method
- Get file stream method
- Get method
- Patch method
- Post method
- Put method

## Capabilities and configuration

The documentation describes:
- URI, including credential-backed URI options;
- system or custom proxy;
- authentication modes (No Authentication, Control Room user token, Basic, AD/NTLM variants, OAuth2 managed by Control Room);
- custom headers;
- content types including form URL-encoded, JSON, XML, text, HTML, multipart/form-data, binary, and custom;
- variable substitution in request bodies;
- failure response capture;
- cookie handling;
- file download / file streaming;
- configurable wait/timeout (documented default 60000 ms);
- SSL/TLS client certificate configuration;
- response output in a Dictionary variable, with response body accessible under the `Body` key.

## Security rules

- Prefer Credential Vault / credential variables for secrets.
- Never generate a bot with hardcoded passwords, API keys, or bearer tokens.
- Avoid enabling insecure HTTPS behavior unless explicitly required and approved.
- Validate destination allowlists and data handling requirements.

## Serialization

The docs explain UI configuration and action semantics, not the complete exported JSON shape. Capture a real export per HTTP method and authentication/content-type combination before generating.
