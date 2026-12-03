# Primary-source manifest (Stage IV, retrieved 2026-12-01/02 UTC)

## Git repositories (HEAD commit = content hash of the whole tree)
- https://github.com/mechanize-work/gba-eval.git  HEAD e39dc39598968a972ccd173e5c216c3bd6ca6da8  commits=4
- https://github.com/mechanize-work/gba-eval-attempts.git  HEAD 8f3608a24a12ce436681c6479e1231d44bfdeeca  commits=1
- https://github.com/mechanize-work/gba-eval-attempt-claude-opus-4-8.git  HEAD c0624c34ad7a12be592242df7fb573c962c0f4e6  commits=64
- https://github.com/mechanize-work/gba-eval-attempt-claude-fable-5.git  HEAD 2b059ebca1f90f06f894c4f7a786a40568969d57  commits=82
- https://github.com/mechanize-work/gba-eval-attempt-gpt-5-5.git  HEAD 9e23861a25a83105f589891801aa60db03ac782d  commits=99
- https://github.com/mechanize-work/gba-eval-attempt-grok-4-5.git  HEAD e803d7893014e6f272a9d346edfa9cc70bb79cfd  commits=99

## Transcripts (sha256)
- opus-4-8/transcripts/transcript.html  5c69f07336c6c68135d4031dbf7784ed7c789a03166b91f973693108f0cb3514  4332214 bytes
- att-claude-fable-5/transcripts/transcript.html  7e38228e311ae47b950d55dd395d5792c49d89c83c205c636502480c5abf4b04  5438595 bytes
- att-gpt-5-5/transcripts/transcript.html  723251172428b37bd31f8975752d735ad7d79d7f1184e926ef1e14c3c033d5a6  34064662 bytes
- att-grok-4-5/transcripts/transcript.html  520e2b3f1e4ca4d0649b37e39560129a884c92e4122b4f4f63f590086e659d24  15199604 bytes

## gba-eval key files (sha256)
- corpus/grader.yaml  fa563bb5f4ddc887a671af3265e58b2bd955b2e55af79e105ce2581860fab5be
- corpus/testcases.json  41ce4ad3358b265b912f6780dadbb9a9a1c2fae60463b34b8e561e10a50d2a6c
- reference/mesen.wasm  9272c44a5dea4bd671089ba09bfbbc2a33342b564ffbc5f2cee971255e6f630f
- harness/grader/src/main.rs  397661033bcde4245b3ecda46ba25074dff1fe3d97860732b0fd0095e8761ee5
- quickstart/task/Dockerfile  4073aae24b6b7ca4fb82179a93644fcb2d69a1c58d424fad2adb1d26d3b097fa
- spec/gen_bios_stub.py  934607eeeb9ffe69f1c13df121fb4117b0ba946f9246c34679de364ab016c87a
- generated spec/gba_bios_stub.bin (gen_bios_stub.py)  86c698ba0144f49dd3f625c11a3c9a79abccfd15a03cba764fdbb21ef2173d5f

## Native candidate libraries built in Stage IV (sha256)
- 2301a4883d832d276cdb1f6394d8a5ca5262bbcee47840e4536748dc9ce058d9  att-grok-4-5-7b48769.so
- ff6c62b5bbd27296a9f3a580ac8de2a476db8f57620cac390ddea502cf30fe0f  grok-4-5-preoracle-ev38.so
- a7be2b0ac63e1ed4c22cc47a73d7695d16d89c458d3ad4b018f73341f3c57093  opus-4-8-2694e67.so
- 4502932297e07051a20fd408c64b034767dec95af572a2f0f0eb7bea5b154c27  opus-4-8-659ac31.so
- f3182da24483093fc6dd0abcb066a39eef97a4ad60d26a0e16be493dea9e4486  opus-4-8-c0624c3.so

## Opus 4.8 autosave log (public repo)
- c92f3ea 2026-05-28 19:00:48 +0000 auto-save [0m, 0c tok, $0.00]
- 9a87cfb 2026-05-28 19:15:52 +0000 auto-save [16m, 148Kc tok, $8.37]
- 2694e67 2026-05-28 19:45:56 +0000 auto-save [46m, 395Kc tok, $26.36]
- 4dc5f7a 2026-05-28 20:00:58 +0000 auto-save [1h01m, 507Kc tok, $46.01]
- b9fc3cf 2026-05-28 20:16:00 +0000 auto-save [1h16m, 598Kc tok, $59.00]
- 3527d45 2026-05-28 20:31:02 +0000 auto-save [1h31m, 645Kc tok, $68.22]
- a00f702 2026-05-28 20:46:04 +0000 auto-save [1h46m, 757Kc tok, $89.25]
- 659ac31 2026-05-28 21:01:07 +0000 auto-save [2h01m, 845Kc tok, $111.67]
- b0dfd03 2026-05-28 21:16:09 +0000 auto-save [2h16m, 901Kc tok, $124.08]
- b9c43b8 2026-05-28 21:31:12 +0000 auto-save [2h31m, 964Kc tok, $152.30]
- 04a9b08 2026-05-28 21:46:14 +0000 auto-save [2h46m, 1.04Mc tok, $173.28]
- d082ea5 2026-05-28 22:01:16 +0000 auto-save [3h01m, 1.12Mc tok, $195.80]
