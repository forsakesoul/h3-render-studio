Source chain:

- Adapted from HeyGen HyperFrames `registry/examples/product-promo` at commit 3baf81f9a92615507f76fe8de33e489034ee77ec
  (https://github.com/heygen-com/hyperframes/tree/3baf81f9a92615507f76fe8de33e489034ee77ec/registry/examples/product-promo).
- Also distributed by OpenMotion `template-library/product-promo` at commit 8a739a791350d5c050796758c1bb61e3b31aef4a
  (https://github.com/nexu-io/openmotion/tree/8a739a791350d5c050796758c1bb61e3b31aef4a/template-library/product-promo).
- Upstream code is licensed under Apache-2.0; the template `LICENSE` is the upstream file, unchanged.

Upstream notices:

- The HeyGen HyperFrames commit has no `NOTICE` file for this example.
- OpenMotion ships `template-library/NOTICE.md` at the pinned commit, and it covers these examples
  (https://github.com/nexu-io/openmotion/blob/8a739a791350d5c050796758c1bb61e3b31aef4a/template-library/NOTICE.md).
  The parts that still apply to this adaptation are reproduced here:

  > Source: https://github.com/heygen-com/hyperframes/tree/3baf81f9a92615507f76fe8de33e489034ee77ec/registry/examples
  >
  > Upstream project: HeyGen Hyperframes. Distributed under the upstream Apache-2.0 license in `LICENSE`.
  >
  > Included examples: Product Promo, NYT Graph, Decision Tree. Source files and registry metadata originate at the above commit.

- The rest of that notice covers OpenMotion's own additions (vendored GSAP 3.14.2, Inter fonts,
  resource-path updates, gallery posters) and notes that original example artwork remains credited
  upstream. None of those are part of this adaptation, so those parts do not apply.

H3 Studio changes:

- Demo scenes are replaced with a title card, the local H3 clip (`shot.mp4`) and a duration-aware caption track.
  Upstream example artwork and gallery posters are not shipped.
- The GSAP runtime is removed and no Inter font is used; animations are CSS `@keyframes`, and the root element sets `data-no-timeline`.
- The title font is referenced with `@font-face { src: local("PingFang SC") }`; no font file is shipped.
- The shot is muted or unmuted according to whether the source clip has an audio track.
