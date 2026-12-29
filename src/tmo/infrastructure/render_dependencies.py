"""Classify browser resource failures using observed viewport and DOM evidence."""
from urllib.parse import urlsplit, urlunsplit
import re
import hashlib

NONVISUAL = re.compile(r"(^|[./_?&=;-])(analytics|telemetry|tracking|tracker|pixel|doubleclick|adsystem|adservice|advertising|adsbygoogle|googletagmanager|audience|adtech|marfeel|boomerang|liveramp|taboola|googlesyndication|retargetly)([./_?&=;-]|$)", re.I)


def classify_resource(resource, evidence, page_rendered):
    kind = resource["resource_type"]
    parts = urlsplit(resource["url"])
    signal = (parts.netloc + parts.path + " " + evidence.get("context", ""))[:4096]
    visible = bool(evidence.get("visible"))
    fallback = bool(evidence.get("fallback"))
    if resource.get("main"):
        importance, reason = "CRITICAL", "main document"
    elif evidence.get("advertising") or (NONVISUAL.search(signal) and not (kind == "image" and visible and evidence.get("editorial"))):
        importance, reason = "NON_BLOCKING", "advertising or measurement integration"
    elif kind == "font" or evidence.get("font_stylesheet"):
        importance, reason = "DEGRADABLE", "system font fallback"
    elif kind == "stylesheet" and evidence.get("layout") and not evidence.get("fallback"):
        importance, reason = "CRITICAL", "active layout stylesheet without verified fallback"
    elif kind == "image" and visible and evidence.get("editorial") and not fallback:
        importance, reason = "CRITICAL", "visible editorial image without verified fallback"
    elif kind in ("stylesheet", "script") and (evidence.get("essential") or not page_rendered):
        importance, reason = "CRITICAL", "rendering dependency for incomplete visible page"
    else:
        importance, reason = "DEGRADABLE", "secondary or unproven viewport dependency"
    clean = (urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1], parts.path, "", ""))
             if parts.scheme in ("http", "https") else "inline-resource")
    identity_url = urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1], parts.path, parts.query, ""))
    return {"url": clean[:2048], "resource_key": hashlib.sha256(identity_url.encode()).hexdigest(),
            "resource_type": kind, "status": resource.get("status"),
            "failed": bool(resource.get("failed")), "importance": importance, "reason": reason,
            "visible": visible, "fallback": fallback}


VIEWPORT_EVIDENCE = r'''(input) => {
 const urls=input.urls, region=input.height, regionWidth=input.width;
 const wanted = new Set(urls), found = {};
 const visible = e => {
   const r=e.getBoundingClientRect(), s=getComputedStyle(e);
   return r.width>0 && r.height>0 && (region ? r.bottom+scrollY>0 && r.top+scrollY<region :
     r.bottom>0 && r.top<innerHeight) && (regionWidth ?
     r.right+scrollX>0 && r.left+scrollX<regionWidth : r.right>0 && r.left<innerWidth) && s.visibility!=='hidden' &&
     s.display!=='none' && Number(s.opacity)>0;
 };
 const rendered = Array.from(document.querySelectorAll('main,article,h1,h2,p,img,video,svg'))
   .slice(0,1500).some(e => visible(e) && (e.textContent.trim().length>0 ||
     (e.tagName==='IMG' && e.complete && e.naturalWidth>0) || e.tagName==='SVG'));
 const add = (url,e) => {
   if (!wanted.has(url)) return;
   const parent=e.closest('figure,picture,article,main') || e.parentElement;
   const context=[e.id,e.className?.baseVal || e.className,e.getAttribute('alt')||'',
     e.getAttribute('aria-label')||'',e.parentElement?.className||''].join(' ').slice(0,500);
   const ad=!!e.closest('[data-ad], [data-ad-slot], .advertisement, .advertising, .ad-slot, .ad-container, [aria-label="Advertisement"]');
   let nearHeading=false, ancestor=e.parentElement;
   for (let n=0; ancestor && n<4; n++, ancestor=ancestor.parentElement) {
     if (ancestor.matches('body,header,nav,footer')) break;
     if (ancestor.querySelector('h1,h2,h3,h4,[role="heading"]')) {nearHeading=true; break;}
   }
   const editorial=(!!e.closest('article,main,figure,[role="main"]') || nearHeading) &&
     !e.closest('header,nav,footer') && !/logo|brand|icon|avatar/i.test(context);
   let shown=visible(e);
   if (!shown && e.tagName==='IMG' && !e.naturalWidth && e.closest('figure,picture') && parent && visible(parent) &&
       (e.width>=100 || e.height>=60 || parent.getBoundingClientRect().width>=120)) shown=true;
   const fallbackParent=e.closest('figure,picture');
   const fallback=!!(fallbackParent && Array.from(fallbackParent.querySelectorAll('img')).some(
      other => other!==e && other.complete && other.naturalWidth>0 && visible(other)));
   const stylesheet=e.tagName==='LINK' && e.relList.contains('stylesheet');
   const media=stylesheet && (!e.media || matchMedia(e.media).matches);
   const fontStylesheet=stylesheet && /fonts\.googleapis\.com\/(css|css2)([?]|$)|fonts\.bunny\.net\/css/i.test(url);
   // Component styles matter only when their component is in the viewport.
   const component=stylesheet && /(?:^|[\/.@_-])(splide|swiper|slick)(?:[\/.@_-]|$)/i.exec(url);
   const componentVisible=component && Array.from(document.querySelectorAll('.'+component[1].toLowerCase()))
     .slice(0,100).some(visible);
   const layout=!!(stylesheet && media && !e.disabled && e.closest('head') && !fontStylesheet &&
     (!component || componentVisible));
   const item={visible:shown, editorial, fallback, advertising:ad, context,
     layout, font_stylesheet:fontStylesheet, essential:e.hasAttribute('data-tmo-essential')};
   if (!found[url] || shown) found[url]=item;
 };
 for (const e of Array.from(document.querySelectorAll('img,script[src],link[href],iframe[src],source[srcset]')).slice(0,2500)) {
   const url=e.currentSrc || e.src || e.href;
   if (url) add(url,e);
 }
 for (const e of Array.from(document.querySelectorAll('main *,article *,[style*="background"]')).slice(0,1200)) {
   if (!visible(e)) continue;
   const bg=getComputedStyle(e).backgroundImage;
   for (const m of bg.matchAll(/url\(["']?(.*?)["']?\)/g)) add(m[1],e);
 }
 const broken=[];
 for (const e of Array.from(document.images).slice(0,2500)) {
   if (!e.currentSrc || (e.complete && e.naturalWidth)) continue;
   const r=e.getBoundingClientRect();
   if (!visible(e) && !(e.closest('figure,picture') && visible(e.closest('figure,picture')) &&
       (e.width>=100 || e.height>=60))) continue;
   const url=/^https?:/i.test(e.currentSrc) ? e.currentSrc : 'inline-resource';
   if (url==='inline-resource') {
     const editorial=!!e.closest('article,main,figure,[role="main"]') && !e.closest('header,nav,footer');
     broken.push({url, evidence:{visible:true,editorial,fallback:false}});
   } else if (found[url]) broken.push({url,evidence:found[url]});
 }
 return {rendered, found, broken};
}''';
