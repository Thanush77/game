# Apple release research — checked 2026-10-24

Apple's 2.5.2 restricts downloaded executable functionality. Section 4.7 covers
streaming games and specified downloadable emulator content; this does not
automatically authorize a replacement native runtime or external JIT. Its
conditions include privacy/content controls, permitted native API exposure,
consent, indexing and age safeguards. HALLOW must present its exact model to
review. [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/).

Engineering decision: bundle the interpreter, fetch bounded original guest/data
capsules, and keep the AAA stream client on public APIs. The present large
development app still links historical runtime experiments and is not the
clean distribution candidate. A successful development signature is not App
Store approval. Remove experimental/debug dependencies from a distinct release
target only after regression and data-migration checks.

Since April 28, 2026, submissions require Xcode 26+ and the iOS 26+ SDK.
This Mac's Xcode16.1/iOS18.1 output cannot satisfy that submission gate.
Use an authorized supported build machine; do not modify the customer's flow.
[Submission requirements](https://developer.apple.com/news/upcoming-requirements/),
[Xcode system requirements](https://developer.apple.com/xcode/system-requirements).

`PrivacyInfo.xcprivacy` declares elapsed/app-event timing, own preferences,
app-container file metadata and disk-space checks. It is a first-party manifest,
not a completed third-party privacy audit. Verify every linked SDK, purpose
string, collection disclosure and actual API use before release.
[Required reasons](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype).

UTM SE's maintainer documents an App Store interpreter without JIT and reduced
performance for older/lighter systems. That establishes a relevant precedent,
not HALLOW approval or AAA performance.
[UTM iOS documentation](https://docs.getutm.app/installation/ios/).

Release work also needs distribution signing, content rights, account deletion
where applicable, accessible UI, purchase handling, review instructions and a
working hosted service. These are engineering release gates, not assurances.
