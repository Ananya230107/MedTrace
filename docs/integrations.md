# Integration boundaries

## WhatsApp Cloud API

WhatsApp delivery is not implemented or active. The repository has no
configured Meta app, access token, phone-number ID, webhook verification
secret, or approved message templates. Do not send user data to WhatsApp until
the application owner has configured those credentials and approved the
privacy, consent, template, and retention requirements.

Future delivery should sit behind a provider interface with an operation
equivalent to:

```text
send_template_message(recipient, template_name, language, parameters)
    -> provider_message_id
```

The caller should pass only an opted-in recipient and approved template data.
Webhook callbacks must verify Meta's signature before updating delivery
status. Credentials belong in a managed secret store, never in source control.

## Evidence storage

Local development stores uploaded evidence and extracted text in the MedTrace
SQLite database. AWS mode stores originals and extracted text as private S3
objects and metadata in the existing DynamoDB table. Evidence remains
unverified source material; OCR and malware scanning are not implemented.
