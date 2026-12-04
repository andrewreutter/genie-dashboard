/******************************************************************************
Copyright (c) Microsoft Corporation.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
PERFORMANCE OF THIS SOFTWARE.
***************************************************************************** */
/* global Reflect, Promise, SuppressedError, Symbol, Iterator */


function __decorate(decorators, target, key, desc) {
    var c = arguments.length, r = c < 3 ? target : desc === null ? desc = Object.getOwnPropertyDescriptor(target, key) : desc, d;
    if (typeof Reflect === "object" && typeof Reflect.decorate === "function") r = Reflect.decorate(decorators, target, key, desc);
    else for (var i = decorators.length - 1; i >= 0; i--) if (d = decorators[i]) r = (c < 3 ? d(r) : c > 3 ? d(target, key, r) : d(target, key)) || r;
    return c > 3 && r && Object.defineProperty(target, key, r), r;
}

typeof SuppressedError === "function" ? SuppressedError : function (error, suppressed, message) {
    var e = new Error(message);
    return e.name = "SuppressedError", e.error = error, e.suppressed = suppressed, e;
};

/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t$2=globalThis,e$2=t$2.ShadowRoot&&(void 0===t$2.ShadyCSS||t$2.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,s$2=Symbol(),o$4=new WeakMap;let n$3 = class n{constructor(t,e,o){if(this._$cssResult$=true,o!==s$2)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e;}get styleSheet(){let t=this.o;const s=this.t;if(e$2&&void 0===t){const e=void 0!==s&&1===s.length;e&&(t=o$4.get(s)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),e&&o$4.set(s,t));}return t}toString(){return this.cssText}};const r$4=t=>new n$3("string"==typeof t?t:t+"",void 0,s$2),i$3=(t,...e)=>{const o=1===t.length?t[0]:e.reduce((e,s,o)=>e+(t=>{if(true===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[o+1],t[0]);return new n$3(o,t,s$2)},S$1=(s,o)=>{if(e$2)s.adoptedStyleSheets=o.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const e of o){const o=document.createElement("style"),n=t$2.litNonce;void 0!==n&&o.setAttribute("nonce",n),o.textContent=e.cssText,s.appendChild(o);}},c$2=e$2?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return r$4(e)})(t):t;

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const{is:i$2,defineProperty:e$1,getOwnPropertyDescriptor:h$1,getOwnPropertyNames:r$3,getOwnPropertySymbols:o$3,getPrototypeOf:n$2}=Object,a$1=globalThis,c$1=a$1.trustedTypes,l$1=c$1?c$1.emptyScript:"",p$1=a$1.reactiveElementPolyfillSupport,d$1=(t,s)=>t,u$1={toAttribute(t,s){switch(s){case Boolean:t=t?l$1:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t);}return t},fromAttribute(t,s){let i=t;switch(s){case Boolean:i=null!==t;break;case Number:i=null===t?null:Number(t);break;case Object:case Array:try{i=JSON.parse(t);}catch(t){i=null;}}return i}},f$1=(t,s)=>!i$2(t,s),b$1={attribute:true,type:String,converter:u$1,reflect:false,useDefault:false,hasChanged:f$1};Symbol.metadata??=Symbol("metadata"),a$1.litPropertyMetadata??=new WeakMap;let y$1 = class y extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t);}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,s=b$1){if(s.state&&(s.attribute=false),this._$Ei(),this.prototype.hasOwnProperty(t)&&((s=Object.create(s)).wrapped=true),this.elementProperties.set(t,s),!s.noAccessor){const i=Symbol(),h=this.getPropertyDescriptor(t,i,s);void 0!==h&&e$1(this.prototype,t,h);}}static getPropertyDescriptor(t,s,i){const{get:e,set:r}=h$1(this.prototype,t)??{get(){return this[s]},set(t){this[s]=t;}};return {get:e,set(s){const h=e?.call(this);r?.call(this,s),this.requestUpdate(t,h,i);},configurable:true,enumerable:true}}static getPropertyOptions(t){return this.elementProperties.get(t)??b$1}static _$Ei(){if(this.hasOwnProperty(d$1("elementProperties")))return;const t=n$2(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties);}static finalize(){if(this.hasOwnProperty(d$1("finalized")))return;if(this.finalized=true,this._$Ei(),this.hasOwnProperty(d$1("properties"))){const t=this.properties,s=[...r$3(t),...o$3(t)];for(const i of s)this.createProperty(i,t[i]);}const t=this[Symbol.metadata];if(null!==t){const s=litPropertyMetadata.get(t);if(void 0!==s)for(const[t,i]of s)this.elementProperties.set(t,i);}this._$Eh=new Map;for(const[t,s]of this.elementProperties){const i=this._$Eu(t,s);void 0!==i&&this._$Eh.set(i,t);}this.elementStyles=this.finalizeStyles(this.styles);}static finalizeStyles(s){const i=[];if(Array.isArray(s)){const e=new Set(s.flat(1/0).reverse());for(const s of e)i.unshift(c$2(s));}else void 0!==s&&i.push(c$2(s));return i}static _$Eu(t,s){const i=s.attribute;return  false===i?void 0:"string"==typeof i?i:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=false,this.hasUpdated=false,this._$Em=null,this._$Ev();}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this));}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.();}removeController(t){this._$EO?.delete(t);}_$E_(){const t=new Map,s=this.constructor.elementProperties;for(const i of s.keys())this.hasOwnProperty(i)&&(t.set(i,this[i]),delete this[i]);t.size>0&&(this._$Ep=t);}createRenderRoot(){const t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return S$1(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(true),this._$EO?.forEach(t=>t.hostConnected?.());}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.());}attributeChangedCallback(t,s,i){this._$AK(t,i);}_$ET(t,s){const i=this.constructor.elementProperties.get(t),e=this.constructor._$Eu(t,i);if(void 0!==e&&true===i.reflect){const h=(void 0!==i.converter?.toAttribute?i.converter:u$1).toAttribute(s,i.type);this._$Em=t,null==h?this.removeAttribute(e):this.setAttribute(e,h),this._$Em=null;}}_$AK(t,s){const i=this.constructor,e=i._$Eh.get(t);if(void 0!==e&&this._$Em!==e){const t=i.getPropertyOptions(e),h="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:u$1;this._$Em=e;const r=h.fromAttribute(s,t.type);this[e]=r??this._$Ej?.get(e)??r,this._$Em=null;}}requestUpdate(t,s,i,e=false,h){if(void 0!==t){const r=this.constructor;if(false===e&&(h=this[t]),i??=r.getPropertyOptions(t),!((i.hasChanged??f$1)(h,s)||i.useDefault&&i.reflect&&h===this._$Ej?.get(t)&&!this.hasAttribute(r._$Eu(t,i))))return;this.C(t,s,i);} false===this.isUpdatePending&&(this._$ES=this._$EP());}C(t,s,{useDefault:i,reflect:e,wrapped:h},r){i&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,r??s??this[t]),true!==h||void 0!==r)||(this._$AL.has(t)||(this.hasUpdated||i||(s=void 0),this._$AL.set(t,s)),true===e&&this._$Em!==t&&(this._$Eq??=new Set).add(t));}async _$EP(){this.isUpdatePending=true;try{await this._$ES;}catch(t){Promise.reject(t);}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,s]of this._$Ep)this[t]=s;this._$Ep=void 0;}const t=this.constructor.elementProperties;if(t.size>0)for(const[s,i]of t){const{wrapped:t}=i,e=this[s];true!==t||this._$AL.has(s)||void 0===e||this.C(s,void 0,i,e);}}let t=false;const s=this._$AL;try{t=this.shouldUpdate(s),t?(this.willUpdate(s),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(s)):this._$EM();}catch(s){throw t=false,this._$EM(),s}t&&this._$AE(s);}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=true,this.firstUpdated(t)),this.updated(t);}_$EM(){this._$AL=new Map,this.isUpdatePending=false;}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return  true}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM();}updated(t){}firstUpdated(t){}};y$1.elementStyles=[],y$1.shadowRootOptions={mode:"open"},y$1[d$1("elementProperties")]=new Map,y$1[d$1("finalized")]=new Map,p$1?.({ReactiveElement:y$1}),(a$1.reactiveElementVersions??=[]).push("2.1.2");

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t$1=globalThis,i$1=t=>t,s$1=t$1.trustedTypes,e=s$1?s$1.createPolicy("lit-html",{createHTML:t=>t}):void 0,h="$lit$",o$2=`lit$${Math.random().toFixed(9).slice(2)}$`,n$1="?"+o$2,r$2=`<${n$1}>`,l=document,c=()=>l.createComment(""),a=t=>null===t||"object"!=typeof t&&"function"!=typeof t,u=Array.isArray,d=t=>u(t)||"function"==typeof t?.[Symbol.iterator],f="[ \t\n\f\r]",v=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,_=/-->/g,m=/>/g,p=RegExp(`>|${f}(?:([^\\s"'>=/]+)(${f}*=${f}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),g=/'/g,$=/"/g,y=/^(?:script|style|textarea|title)$/i,x=t=>(i,...s)=>({_$litType$:t,strings:i,values:s}),b=x(1),E=Symbol.for("lit-noChange"),A=Symbol.for("lit-nothing"),C=new WeakMap,P=l.createTreeWalker(l,129);function V(t,i){if(!u(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==e?e.createHTML(i):i}const N=(t,i)=>{const s=t.length-1,e=[];let n,l=2===i?"<svg>":3===i?"<math>":"",c=v;for(let i=0;i<s;i++){const s=t[i];let a,u,d=-1,f=0;for(;f<s.length&&(c.lastIndex=f,u=c.exec(s),null!==u);)f=c.lastIndex,c===v?"!--"===u[1]?c=_:void 0!==u[1]?c=m:void 0!==u[2]?(y.test(u[2])&&(n=RegExp("</"+u[2],"g")),c=p):void 0!==u[3]&&(c=p):c===p?">"===u[0]?(c=n??v,d=-1):void 0===u[1]?d=-2:(d=c.lastIndex-u[2].length,a=u[1],c=void 0===u[3]?p:'"'===u[3]?$:g):c===$||c===g?c=p:c===_||c===m?c=v:(c=p,n=void 0);const x=c===p&&t[i+1].startsWith("/>")?" ":"";l+=c===v?s+r$2:d>=0?(e.push(a),s.slice(0,d)+h+s.slice(d)+o$2+x):s+o$2+(-2===d?i:x);}return [V(t,l+(t[s]||"<?>")+(2===i?"</svg>":3===i?"</math>":"")),e]};class S{constructor({strings:t,_$litType$:i},e){let r;this.parts=[];let l=0,a=0;const u=t.length-1,d=this.parts,[f,v]=N(t,i);if(this.el=S.createElement(f,e),P.currentNode=this.el.content,2===i||3===i){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes);}for(;null!==(r=P.nextNode())&&d.length<u;){if(1===r.nodeType){if(r.hasAttributes())for(const t of r.getAttributeNames())if(t.endsWith(h)){const i=v[a++],s=r.getAttribute(t).split(o$2),e=/([.?@])?(.*)/.exec(i);d.push({type:1,index:l,name:e[2],strings:s,ctor:"."===e[1]?I:"?"===e[1]?L:"@"===e[1]?z:H}),r.removeAttribute(t);}else t.startsWith(o$2)&&(d.push({type:6,index:l}),r.removeAttribute(t));if(y.test(r.tagName)){const t=r.textContent.split(o$2),i=t.length-1;if(i>0){r.textContent=s$1?s$1.emptyScript:"";for(let s=0;s<i;s++)r.append(t[s],c()),P.nextNode(),d.push({type:2,index:++l});r.append(t[i],c());}}}else if(8===r.nodeType)if(r.data===n$1)d.push({type:2,index:l});else {let t=-1;for(;-1!==(t=r.data.indexOf(o$2,t+1));)d.push({type:7,index:l}),t+=o$2.length-1;}l++;}}static createElement(t,i){const s=l.createElement("template");return s.innerHTML=t,s}}function M(t,i,s=t,e){if(i===E)return i;let h=void 0!==e?s._$Co?.[e]:s._$Cl;const o=a(i)?void 0:i._$litDirective$;return h?.constructor!==o&&(h?._$AO?.(false),void 0===o?h=void 0:(h=new o(t),h._$AT(t,s,e)),void 0!==e?(s._$Co??=[])[e]=h:s._$Cl=h),void 0!==h&&(i=M(t,h._$AS(t,i.values),h,e)),i}class R{constructor(t,i){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=i;}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:i},parts:s}=this._$AD,e=(t?.creationScope??l).importNode(i,true);P.currentNode=e;let h=P.nextNode(),o=0,n=0,r=s[0];for(;void 0!==r;){if(o===r.index){let i;2===r.type?i=new k(h,h.nextSibling,this,t):1===r.type?i=new r.ctor(h,r.name,r.strings,this,t):6===r.type&&(i=new Z(h,this,t)),this._$AV.push(i),r=s[++n];}o!==r?.index&&(h=P.nextNode(),o++);}return P.currentNode=l,e}p(t){let i=0;for(const s of this._$AV) void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,i),i+=s.strings.length-2):s._$AI(t[i])),i++;}}class k{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,i,s,e){this.type=2,this._$AH=A,this._$AN=void 0,this._$AA=t,this._$AB=i,this._$AM=s,this.options=e,this._$Cv=e?.isConnected??true;}get parentNode(){let t=this._$AA.parentNode;const i=this._$AM;return void 0!==i&&11===t?.nodeType&&(t=i.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,i=this){t=M(this,t,i),a(t)?t===A||null==t||""===t?(this._$AH!==A&&this._$AR(),this._$AH=A):t!==this._$AH&&t!==E&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):d(t)?this.k(t):this._(t);}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t));}_(t){this._$AH!==A&&a(this._$AH)?this._$AA.nextSibling.data=t:this.T(l.createTextNode(t)),this._$AH=t;}$(t){const{values:i,_$litType$:s}=t,e="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=S.createElement(V(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===e)this._$AH.p(i);else {const t=new R(e,this),s=t.u(this.options);t.p(i),this.T(s),this._$AH=t;}}_$AC(t){let i=C.get(t.strings);return void 0===i&&C.set(t.strings,i=new S(t)),i}k(t){u(this._$AH)||(this._$AH=[],this._$AR());const i=this._$AH;let s,e=0;for(const h of t)e===i.length?i.push(s=new k(this.O(c()),this.O(c()),this,this.options)):s=i[e],s._$AI(h),e++;e<i.length&&(this._$AR(s&&s._$AB.nextSibling,e),i.length=e);}_$AR(t=this._$AA.nextSibling,s){for(this._$AP?.(false,true,s);t!==this._$AB;){const s=i$1(t).nextSibling;i$1(t).remove(),t=s;}}setConnected(t){ void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t));}}class H{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,i,s,e,h){this.type=1,this._$AH=A,this._$AN=void 0,this.element=t,this.name=i,this._$AM=e,this.options=h,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=A;}_$AI(t,i=this,s,e){const h=this.strings;let o=false;if(void 0===h)t=M(this,t,i,0),o=!a(t)||t!==this._$AH&&t!==E,o&&(this._$AH=t);else {const e=t;let n,r;for(t=h[0],n=0;n<h.length-1;n++)r=M(this,e[s+n],i,n),r===E&&(r=this._$AH[n]),o||=!a(r)||r!==this._$AH[n],r===A?t=A:t!==A&&(t+=(r??"")+h[n+1]),this._$AH[n]=r;}o&&!e&&this.j(t);}j(t){t===A?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"");}}class I extends H{constructor(){super(...arguments),this.type=3;}j(t){this.element[this.name]=t===A?void 0:t;}}class L extends H{constructor(){super(...arguments),this.type=4;}j(t){this.element.toggleAttribute(this.name,!!t&&t!==A);}}class z extends H{constructor(t,i,s,e,h){super(t,i,s,e,h),this.type=5;}_$AI(t,i=this){if((t=M(this,t,i,0)??A)===E)return;const s=this._$AH,e=t===A&&s!==A||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,h=t!==A&&(s===A||e);e&&this.element.removeEventListener(this.name,this,s),h&&this.element.addEventListener(this.name,this,t),this._$AH=t;}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t);}}class Z{constructor(t,i,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=i,this.options=s;}get _$AU(){return this._$AM._$AU}_$AI(t){M(this,t);}}const B=t$1.litHtmlPolyfillSupport;B?.(S,k),(t$1.litHtmlVersions??=[]).push("3.3.3");const D=(t,i,s)=>{const e=s?.renderBefore??i;let h=e._$litPart$;if(void 0===h){const t=s?.renderBefore??null;e._$litPart$=h=new k(i.insertBefore(c(),t),t,void 0,s??{});}return h._$AI(t),h};

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const s=globalThis;class i extends y$1{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0;}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const r=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=D(r,this.renderRoot,this.renderOptions);}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(true);}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(false);}render(){return E}}i._$litElement$=true,i["finalized"]=true,s.litElementHydrateSupport?.({LitElement:i});const o$1=s.litElementPolyfillSupport;o$1?.({LitElement:i});(s.litElementVersions??=[]).push("4.2.2");

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t=t=>(e,o)=>{ void 0!==o?o.addInitializer(()=>{customElements.define(t,e);}):customElements.define(t,e);};

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const o={attribute:true,type:String,converter:u$1,reflect:false,hasChanged:f$1},r$1=(t=o,e,r)=>{const{kind:n,metadata:i}=r;let s=globalThis.litPropertyMetadata.get(i);if(void 0===s&&globalThis.litPropertyMetadata.set(i,s=new Map),"setter"===n&&((t=Object.create(t)).wrapped=true),s.set(r.name,t),"accessor"===n){const{name:o}=r;return {set(r){const n=e.get.call(this);e.set.call(this,r),this.requestUpdate(o,n,t,true,r);},init(e){return void 0!==e&&this.C(o,void 0,t,e),e}}}if("setter"===n){const{name:o}=r;return function(r){const n=this[o];e.call(this,r),this.requestUpdate(o,n,t,true,r);}}throw Error("Unsupported decorator location: "+n)};function n(t){return (e,o)=>"object"==typeof o?r$1(t,e,o):((t,e,o)=>{const r=e.hasOwnProperty(o);return e.constructor.createProperty(o,t),r?Object.getOwnPropertyDescriptor(e,o):void 0})(t,e,o)}

/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */function r(r){return n({...r,state:true,attribute:false})}

const MAX_CATALOG_CARDS = 100;
const MAX_FORM_KEYS = 15;
const MAX_STUB_JSON_CHARS = 280;
const STUB_TIMEOUT_MS = 250;
const EPHEMERAL_KEYS = new Set(["instance_id"]);
function normalizeCardType(rawType) {
    const trimmed = rawType.trim();
    if (!trimmed) {
        return null;
    }
    const tag = trimmed.toLowerCase().startsWith("custom:")
        ? trimmed.slice(7).trim()
        : trimmed;
    if (!tag) {
        return null;
    }
    return { tag, cardType: `custom:${tag}` };
}
function isPlainRecord(value) {
    return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}
function compactStubConfig(rawStub, cardType) {
    if (!isPlainRecord(rawStub)) {
        return undefined;
    }
    const cleaned = { type: cardType };
    for (const [key, val] of Object.entries(rawStub)) {
        if (key === "type" || EPHEMERAL_KEYS.has(key)) {
            continue;
        }
        cleaned[key] = val;
    }
    // Skip empty stubs that only contain `type` — they add no schema information.
    if (Object.keys(cleaned).length <= 1) {
        return undefined;
    }
    try {
        const serialized = JSON.stringify(cleaned);
        if (serialized.length <= MAX_STUB_JSON_CHARS) {
            return JSON.parse(serialized);
        }
    }
    catch {
        return undefined;
    }
    // Summarize large stubs to top-level keys + shallow values so prompts stay concise.
    const shallow = { type: cardType };
    for (const [key, val] of Object.entries(cleaned)) {
        if (key === "type") {
            continue;
        }
        if (val === null ||
            typeof val === "boolean" ||
            typeof val === "number" ||
            (typeof val === "string" && val.length <= 80)) {
            shallow[key] = val;
        }
        else if (Array.isArray(val)) {
            shallow[key] = val.length > 0 && typeof val[0] === "string" ? [val[0]] : ["..."];
        }
        else if (isPlainRecord(val)) {
            shallow[key] = "{...}";
        }
        try {
            if (JSON.stringify(shallow).length > MAX_STUB_JSON_CHARS) {
                delete shallow[key];
                break;
            }
        }
        catch {
            delete shallow[key];
        }
    }
    return Object.keys(shallow).length > 1 ? shallow : undefined;
}
function extractFormKeys(ctor) {
    if (typeof ctor.getConfigForm !== "function") {
        return undefined;
    }
    try {
        const form = ctor.getConfigForm();
        if (!form || !Array.isArray(form.schema)) {
            return undefined;
        }
        const keys = [];
        for (const item of form.schema) {
            if (item && typeof item.name === "string" && item.name.trim()) {
                const name = item.name.trim();
                if (!EPHEMERAL_KEYS.has(name) && !keys.includes(name)) {
                    keys.push(name);
                    if (keys.length >= MAX_FORM_KEYS) {
                        break;
                    }
                }
            }
        }
        return keys.length > 0 ? keys : undefined;
    }
    catch {
        return undefined;
    }
}
async function resolveStubConfig(ctor, cardType, hass, entityIds = []) {
    if (typeof ctor.getStubConfig !== "function") {
        return undefined;
    }
    try {
        const maybeResult = ctor.getStubConfig(hass, entityIds, entityIds);
        const resolved = await Promise.race([
            Promise.resolve(maybeResult),
            new Promise((resolve) => setTimeout(() => resolve(undefined), STUB_TIMEOUT_MS)),
        ]);
        return compactStubConfig(resolved, cardType);
    }
    catch {
        return undefined;
    }
}
async function collectFrontendCardCatalog(hass) {
    if (typeof window === "undefined" || !Array.isArray(window.customCards)) {
        return [];
    }
    const entityIds = hass?.states ? Object.keys(hass.states) : [];
    const seen = new Set();
    const metas = [];
    for (const meta of window.customCards) {
        if (!meta || typeof meta !== "object" || typeof meta.type !== "string") {
            continue;
        }
        const normalized = normalizeCardType(meta.type);
        if (!normalized) {
            continue;
        }
        const dedupKey = normalized.cardType.toLowerCase();
        if (seen.has(dedupKey)) {
            continue;
        }
        seen.add(dedupKey);
        metas.push({ meta, ...normalized });
        if (metas.length >= MAX_CATALOG_CARDS) {
            break;
        }
    }
    const entries = await Promise.all(metas.map(async ({ meta, tag, cardType }) => {
        const entry = { card_type: cardType };
        if (typeof meta.name === "string" && meta.name.trim()) {
            entry.name = meta.name.trim();
        }
        if (typeof meta.description === "string" && meta.description.trim()) {
            entry.description = meta.description.trim();
        }
        const ctor = typeof customElements !== "undefined"
            ? customElements.get(tag)
            : undefined;
        if (ctor) {
            const [stubConfig, formKeys] = await Promise.all([
                resolveStubConfig(ctor, cardType, hass, entityIds),
                Promise.resolve(extractFormKeys(ctor)),
            ]);
            if (stubConfig) {
                entry.stub_config = stubConfig;
            }
            if (formKeys) {
                entry.form_keys = formKeys;
            }
        }
        return entry;
    }));
    return entries;
}

function extractErrorMessage$1(err) {
    if (err instanceof Error) {
        return err.message || err.name || "Unknown error";
    }
    if (typeof err === "string") {
        return err.trim() || "Unknown error";
    }
    if (err &&
        typeof err === "object" &&
        "message" in err &&
        typeof err.message === "string") {
        return err.message || "Unknown error";
    }
    return String(err ?? "Unknown error");
}
function serializeConfig(config) {
    try {
        return JSON.stringify(config);
    }
    catch {
        return null;
    }
}
function isValidCardConfig(config) {
    if (!config || typeof config !== "object" || Array.isArray(config)) {
        return false;
    }
    const type = config.type;
    return typeof type === "string" && type.trim().length > 0;
}
function extractHuiErrorMessage(el) {
    const candidate = el;
    if (candidate._config) {
        if (typeof candidate._config.message === "string" &&
            candidate._config.message.trim()) {
            return candidate._config.message.trim();
        }
        if (typeof candidate._config.error === "string" &&
            candidate._config.error.trim()) {
            return candidate._config.error.trim();
        }
    }
    if (typeof candidate.message === "string" && candidate.message.trim()) {
        return candidate.message.trim();
    }
    if (typeof candidate.error === "string" && candidate.error.trim()) {
        return candidate.error.trim();
    }
    const shadowText = el.shadowRoot?.textContent?.trim();
    if (shadowText) {
        return shadowText;
    }
    const lightText = el.textContent?.trim();
    if (lightText) {
        return lightText;
    }
    return "Home Assistant returned an error card for this configuration.";
}
function summarizeEntities(config) {
    const results = [];
    if (typeof config.entity === "string" && config.entity.trim()) {
        results.push(config.entity.trim());
    }
    if (Array.isArray(config.entities)) {
        for (const item of config.entities) {
            if (typeof item === "string" && item.trim()) {
                results.push(item.trim());
            }
            else if (item &&
                typeof item === "object" &&
                "entity" in item &&
                typeof item.entity === "string" &&
                item.entity.trim()) {
                results.push(item.entity.trim());
            }
        }
    }
    return results;
}
let GenieCardBoundary = class GenieCardBoundary extends i {
    constructor() {
        super(...arguments);
        this.highlighted = false;
        this.canUndo = true;
        this._error = null;
        this._dismissed = false;
        this._fallbackMode = false;
        this._cardElement = null;
        this._buildVersion = 0;
        this._lastConfigKey = null;
        this._lastConfigRef = undefined;
        this._hasBuiltOnce = false;
        this._handleUndoClick = () => {
            this.dispatchEvent(new CustomEvent("genie-card-undo", {
                bubbles: true,
                composed: true,
            }));
        };
        this._handleDismissClick = () => {
            this._dismissed = true;
            this.dispatchEvent(new CustomEvent("genie-card-dismiss", {
                bubbles: true,
                composed: true,
                detail: { config: this.config },
            }));
        };
    }
    static { this.styles = i$3 `
    :host {
      display: block;
      min-width: 0;
      border-radius: var(--ha-card-border-radius, 12px);
    }

    :host([highlighted]) {
      animation: genie-card-highlight 1.8s ease-out;
    }

    @keyframes genie-card-highlight {
      0% {
        box-shadow: 0 0 0 2px var(--primary-color, #03a9f4),
          0 0 16px rgba(3, 169, 244, 0.35);
      }
      60% {
        box-shadow: 0 0 0 2px var(--primary-color, #03a9f4),
          0 0 10px rgba(3, 169, 244, 0.2);
      }
      100% {
        box-shadow: 0 0 0 0 transparent;
      }
    }

    .card-mount {
      display: block;
      min-width: 0;
    }

    .card-error {
      padding: 16px;
      border-radius: var(--ha-card-border-radius, 12px);
      border: 1px solid var(--error-color, #db4437);
      background: var(--ha-card-background, var(--card-background-color, #fff));
      color: var(--primary-text-color, #212121);
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .card-error__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }

    .card-error__title {
      font-weight: 600;
      font-size: 0.95rem;
      color: var(--error-color, #db4437);
    }

    .card-error__badge {
      font-family: var(--code-font-family, monospace);
      font-size: 0.75rem;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color, #616161);
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .card-error__detail {
      font-size: 0.875rem;
      line-height: 1.4;
      color: var(--secondary-text-color, #727272);
      word-break: break-word;
    }

    .card-error__actions {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-top: 2px;
    }

    .card-error__btn {
      appearance: none;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.16));
      background: transparent;
      color: var(--primary-text-color, #212121);
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 0.8125rem;
      font-weight: 500;
      cursor: pointer;
      transition: background-color 120ms ease, border-color 120ms ease;
    }

    .card-error__btn:hover:not(:disabled) {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }

    .card-error__btn--primary {
      border-color: var(--primary-color, #03a9f4);
      color: var(--primary-color, #03a9f4);
    }

    .card-error__btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    .card-fallback {
      padding: 16px;
      border-radius: var(--ha-card-border-radius, 12px);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      background: var(--ha-card-background, var(--card-background-color, #fff));
      color: var(--primary-text-color, #212121);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .card-fallback__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }

    .card-fallback__title {
      font-weight: 600;
      font-size: 0.95rem;
    }

    .card-fallback__type {
      font-family: var(--code-font-family, monospace);
      font-size: 0.75rem;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color, #616161);
    }

    .card-fallback__entities {
      font-size: 0.8125rem;
      color: var(--secondary-text-color, #727272);
      word-break: break-word;
    }
  `; }
    connectedCallback() {
        super.connectedCallback();
        if (this.config !== undefined &&
            !this._cardElement &&
            !this._error &&
            !this._fallbackMode) {
            this._scheduleCardBuild();
        }
    }
    disconnectedCallback() {
        this._buildVersion += 1;
        this._clearMountedCard();
        this._lastConfigKey = null;
        this._lastConfigRef = undefined;
        this._hasBuiltOnce = false;
        super.disconnectedCallback();
    }
    updated(changedProperties) {
        super.updated(changedProperties);
        if (changedProperties.has("config")) {
            if (this._hasConfigChanged(this.config)) {
                this._scheduleCardBuild();
            }
        }
        if (changedProperties.has("hass") && this._cardElement && !this._error) {
            this._applyHass(this._cardElement);
        }
    }
    _hasConfigChanged(nextConfig) {
        if (!this._hasBuiltOnce) {
            return true;
        }
        if (nextConfig === this._lastConfigRef) {
            return false;
        }
        const nextKey = serializeConfig(nextConfig);
        if (nextKey !== null && this._lastConfigKey !== null) {
            return nextKey !== this._lastConfigKey;
        }
        return true;
    }
    _clearMountedCard() {
        this._cardElement = null;
        const mount = this.renderRoot.querySelector(".card-mount");
        if (mount) {
            mount.replaceChildren();
        }
    }
    _setError(message) {
        this._clearMountedCard();
        this._fallbackMode = false;
        this._error = message;
    }
    _applyHass(el) {
        if (!this.hass) {
            return;
        }
        try {
            el.hass = this.hass;
        }
        catch (err) {
            this._setError(extractErrorMessage$1(err));
        }
    }
    _scheduleCardBuild() {
        const config = this.config;
        this._hasBuiltOnce = true;
        this._lastConfigRef = config;
        this._lastConfigKey = serializeConfig(config);
        const buildVersion = ++this._buildVersion;
        this._dismissed = false;
        this._error = null;
        this._fallbackMode = false;
        this._clearMountedCard();
        if (!isValidCardConfig(config)) {
            this._setError("Invalid card configuration: missing non-empty 'type'.");
            return;
        }
        void this._buildCard(config, buildVersion);
    }
    async _buildCard(config, buildVersion) {
        try {
            let el = null;
            if (typeof window !== "undefined" &&
                typeof window.loadCardHelpers === "function") {
                const helpers = await window.loadCardHelpers();
                if (buildVersion !== this._buildVersion || !this.isConnected) {
                    return;
                }
                el = await Promise.resolve(helpers.createCardElement(config));
                if (buildVersion !== this._buildVersion || !this.isConnected) {
                    return;
                }
                if (!el || !(el instanceof HTMLElement)) {
                    this._setError("Card helper did not return a valid card element.");
                    return;
                }
            }
            else {
                const tag = config.type.startsWith("custom:")
                    ? config.type.slice(7)
                    : `hui-${config.type}-card`;
                if (typeof customElements !== "undefined" && customElements.get(tag)) {
                    const created = document.createElement(tag);
                    created.setConfig?.(config);
                    el = created;
                }
                else {
                    if (buildVersion !== this._buildVersion || !this.isConnected) {
                        return;
                    }
                    this._fallbackMode = true;
                    return;
                }
            }
            if (buildVersion !== this._buildVersion || !this.isConnected) {
                return;
            }
            if (el.tagName.toLowerCase() === "hui-error-card") {
                this._setError(extractHuiErrorMessage(el));
                return;
            }
            await this.updateComplete;
            if (buildVersion !== this._buildVersion || !this.isConnected) {
                return;
            }
            const mount = this.renderRoot.querySelector(".card-mount");
            if (!mount) {
                this._setError("Card mount container is unavailable.");
                return;
            }
            mount.replaceChildren(el);
            this._cardElement = el;
            this._applyHass(el);
        }
        catch (err) {
            if (buildVersion !== this._buildVersion || !this.isConnected) {
                return;
            }
            this._setError(extractErrorMessage$1(err));
        }
    }
    _renderFallback(config) {
        const title = typeof config.title === "string" && config.title.trim()
            ? config.title.trim()
            : null;
        const entities = summarizeEntities(config);
        const previewLimit = 5;
        const shownEntities = entities.slice(0, previewLimit);
        const extraCount = Math.max(0, entities.length - previewLimit);
        return b `
      <div class="card-fallback" data-card-type=${config.type}>
        <div class="card-fallback__header">
          ${title
            ? b `<span class="card-fallback__title">${title}</span>`
            : A}
          <span class="card-fallback__type">${config.type}</span>
        </div>
        ${shownEntities.length > 0
            ? b `
              <div class="card-fallback__entities">
                ${shownEntities.join(", ")}${extraCount > 0
                ? ` (+${extraCount} more)`
                : ""}
              </div>
            `
            : A}
      </div>
    `;
    }
    render() {
        if (this._dismissed) {
            return A;
        }
        if (this._error) {
            const cardType = this.config &&
                typeof this.config === "object" &&
                typeof this.config.type === "string" &&
                this.config.type.trim()
                ? this.config.type
                : "unknown";
            return b `
        <div class="card-error" role="alert">
          <div class="card-error__header">
            <span class="card-error__title">Card failed to render</span>
            <span class="card-error__badge">${cardType}</span>
          </div>
          <div class="card-error__detail">${this._error}</div>
          <div class="card-error__actions">
            <button
              type="button"
              class="card-error__btn card-error__btn--primary"
              ?disabled=${!this.canUndo}
              @click=${this._handleUndoClick}
            >
              Undo
            </button>
            <button
              type="button"
              class="card-error__btn"
              @click=${this._handleDismissClick}
            >
              Dismiss
            </button>
          </div>
        </div>
      `;
        }
        if (!isValidCardConfig(this.config)) {
            return A;
        }
        if (this._fallbackMode) {
            return this._renderFallback(this.config);
        }
        return b `
      <div class="card-mount" data-card-type=${this.config.type}></div>
    `;
    }
};
__decorate([
    n({ attribute: false })
], GenieCardBoundary.prototype, "hass", void 0);
__decorate([
    n({ attribute: false })
], GenieCardBoundary.prototype, "config", void 0);
__decorate([
    n({ type: Boolean, reflect: true })
], GenieCardBoundary.prototype, "highlighted", void 0);
__decorate([
    n({ type: Boolean })
], GenieCardBoundary.prototype, "canUndo", void 0);
__decorate([
    r()
], GenieCardBoundary.prototype, "_error", void 0);
__decorate([
    r()
], GenieCardBoundary.prototype, "_dismissed", void 0);
__decorate([
    r()
], GenieCardBoundary.prototype, "_fallbackMode", void 0);
GenieCardBoundary = __decorate([
    t("genie-card-boundary")
], GenieCardBoundary);

const panelStyles = i$3 `
  *,
  *::before,
  *::after {
    box-sizing: border-box;
  }

  :host {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 100vh;
    width: 100%;
    box-sizing: border-box;
    background: var(--primary-background-color, #fafafa);
    color: var(--primary-text-color, #212121);
    font-family: var(
      --paper-font-body1_-_font-family,
      Roboto,
      -apple-system,
      BlinkMacSystemFont,
      "Segoe UI",
      Oxygen,
      Ubuntu,
      Cantarell,
      sans-serif
    );
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
    overflow: hidden;
  }

  /* ==========================================================================
     Protected Host Shell
     ========================================================================== */

  .shell {
    flex-shrink: 0;
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    background: var(--secondary-background-color, #f5f5f5);
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  }

  /* ==========================================================================
     Header
     ========================================================================== */

  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 56px;
    padding: 8px 20px;
    background: var(--app-header-background-color, var(--primary-color, #03a9f4));
    color: var(--app-header-text-color, #ffffff);
  }

  .header__left {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    flex: 1 1 auto;
  }

  .header__title {
    margin: 0;
    font-size: 1.25rem;
    font-weight: 500;
    line-height: 1.3;
    letter-spacing: -0.01em;
    color: inherit;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
    color: inherit;
    font-size: 0.75rem;
    font-weight: 500;
    line-height: 1.2;
    white-space: nowrap;
    animation: genie-fade-in 180ms ease-out;
  }

  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent-color, #ff9800);
    flex-shrink: 0;
    animation: genie-pulse 1.4s ease-in-out infinite;
  }

  .header__actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }

  .revision-badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    color: inherit;
    font-size: 0.75rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    user-select: none;
  }

  /* ==========================================================================
     Shared Buttons
     ========================================================================== */

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 34px;
    padding: 0 12px;
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.1);
    color: inherit;
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    line-height: 1;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      opacity 140ms ease,
      transform 100ms ease;
    user-select: none;
    white-space: nowrap;
  }

  .btn:hover:not(:disabled) {
    background: rgba(255, 255, 255, 0.2);
    border-color: rgba(255, 255, 255, 0.36);
  }

  .btn:active:not(:disabled) {
    transform: translateY(1px);
  }

  .btn:focus-visible {
    outline: 2px solid var(--accent-color, #ff9800);
    outline-offset: 2px;
  }

  .btn:disabled {
    opacity: 0.42;
    cursor: not-allowed;
  }

  .btn--icon {
    width: 34px;
    padding: 0;
  }

  /* ==========================================================================
     Prompt Bar Composer
     ========================================================================== */

  .prompt-bar {
    padding: 12px 20px;
    background: var(--secondary-background-color, #f5f5f5);
  }

  .prompt-bar__composer {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 6px 8px 6px 14px;
    background: var(--card-background-color, #ffffff);
    border: 1.5px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.06));
    transition:
      border-color 160ms ease,
      box-shadow 160ms ease;
  }

  .prompt-bar__composer:focus-within {
    border-color: var(--primary-color, #03a9f4);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary-color, #03a9f4) 18%, transparent);
  }

  .prompt-bar__input {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 36px;
    max-height: 120px;
    padding: 7px 0;
    border: none;
    outline: none;
    background: transparent;
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.9375rem;
    line-height: 1.45;
    resize: none;
    overflow-y: auto;
  }

  .prompt-bar__input::placeholder {
    color: var(--secondary-text-color, #727272);
    opacity: 0.85;
    transition: opacity 220ms ease;
  }

  .prompt-bar__input:focus::placeholder {
    opacity: 0.55;
  }

  .prompt-bar__input:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .prompt-bar__controls {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .prompt-bar__suggest {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 34px;
    padding: 0 11px;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: 8px;
    background: var(--secondary-background-color, #f5f5f5);
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    white-space: nowrap;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .prompt-bar__suggest:hover:not(:disabled) {
    border-color: var(--accent-color, #ff9800);
    color: var(--accent-color, #ff9800);
    background: color-mix(in srgb, var(--accent-color, #ff9800) 10%, transparent);
  }

  .prompt-bar__suggest:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  .prompt-bar__suggest:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .prompt-bar__suggest--loading {
    pointer-events: none;
  }

  .prompt-bar__agent-select {
    height: 34px;
    max-width: 190px;
    padding: 0 26px 0 10px;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: 8px;
    background-color: var(--secondary-background-color, #f5f5f5);
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    text-overflow: ellipsis;
    transition:
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .prompt-bar__agent-select:hover:not(:disabled) {
    border-color: var(--primary-color, #03a9f4);
  }

  .prompt-bar__agent-select:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  .prompt-bar__agent-select:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .prompt-bar__submit {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 34px;
    padding: 0 14px;
    border: none;
    border-radius: 8px;
    background: var(--primary-color, #03a9f4);
    color: #ffffff;
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition:
      filter 140ms ease,
      opacity 140ms ease,
      transform 100ms ease;
  }

  .prompt-bar__submit:hover:not(:disabled) {
    filter: brightness(1.08);
  }

  .prompt-bar__submit:active:not(:disabled) {
    transform: translateY(1px);
  }

  .prompt-bar__submit:focus-visible {
    outline: 2px solid var(--accent-color, #ff9800);
    outline-offset: 2px;
  }

  .prompt-bar__submit:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  .spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    border: 2px solid currentColor;
    border-right-color: transparent;
    border-radius: 50%;
    flex-shrink: 0;
    animation: genie-spin 700ms linear infinite;
  }

  /* ==========================================================================
     Assistant Message Banner
     ========================================================================== */

  .assistant-banner {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 20px;
    background: var(--card-background-color, #ffffff);
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-left: 3px solid var(--primary-color, #03a9f4);
    color: var(--primary-text-color, #212121);
    animation: genie-fade-in 200ms ease-out;
  }

  .assistant-banner__content {
    flex: 1 1 auto;
    min-width: 0;
  }

  .assistant-banner__text {
    margin: 0;
    font-size: 0.875rem;
    line-height: 1.5;
    color: var(--primary-text-color, #212121);
    white-space: pre-wrap;
    word-break: break-word;
  }

  .assistant-banner__text--collapsed {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .assistant-banner__actions {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }

  .assistant-banner__actions button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 28px;
    height: 28px;
    padding: 0 8px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--secondary-text-color, #727272);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .assistant-banner__actions button:hover {
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    color: var(--primary-text-color, #212121);
  }

  .assistant-banner__actions button:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  /* ==========================================================================
     Error Banner
     ========================================================================== */

  .error-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 20px;
    background: color-mix(in srgb, var(--error-color, #db4437) 10%, var(--card-background-color, #ffffff));
    border-top: 1px solid color-mix(in srgb, var(--error-color, #db4437) 30%, transparent);
    border-left: 3px solid var(--error-color, #db4437);
    color: var(--error-color, #db4437);
    font-size: 0.875rem;
    animation: genie-fade-in 180ms ease-out;
  }

  .error-banner__text {
    flex: 1 1 auto;
    min-width: 0;
    margin: 0;
    line-height: 1.45;
    word-break: break-word;
  }

  .error-banner__dismiss {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: inherit;
    font-size: 1.125rem;
    line-height: 1;
    cursor: pointer;
    flex-shrink: 0;
    transition: background-color 140ms ease;
  }

  .error-banner__dismiss:hover {
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent);
  }

  .error-banner__dismiss:focus-visible {
    outline: 2px solid var(--error-color, #db4437);
    outline-offset: 1px;
  }

  /* ==========================================================================
     Main Card Canvas
     ========================================================================== */

  .canvas {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 20px;
    background: var(--primary-background-color, #fafafa);
  }

  .canvas--grid {
    display: grid;
    grid-template-columns: repeat(var(--genie-columns, 2), minmax(0, 1fr));
    gap: 16px;
    align-items: start;
    align-content: start;
  }

  .canvas--masonry {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
    align-items: start;
    align-content: start;
  }

  .canvas--grid > genie-card-boundary[full-width],
  .canvas--masonry > genie-card-boundary[full-width] {
    grid-column: 1 / -1;
  }

  /* ==========================================================================
     Empty State
     ========================================================================== */

  .empty-state {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 100%;
    padding: 32px 16px;
    animation: genie-fade-in 260ms ease-out;
  }

  .empty-state__card {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    max-width: 460px;
    width: 100%;
    padding: 36px 28px;
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 2px 8px rgba(0, 0, 0, 0.06));
  }

  .empty-state__icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 56px;
    height: 56px;
    margin-bottom: 16px;
    border-radius: 16px;
    background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
    color: var(--primary-color, #03a9f4);
    font-size: 1.75rem;
    line-height: 1;
  }

  .empty-state__title {
    margin: 0 0 8px;
    font-size: 1.125rem;
    font-weight: 600;
    color: var(--primary-text-color, #212121);
  }

  .empty-state__subtitle {
    margin: 0;
    font-size: 0.9rem;
    line-height: 1.55;
    color: var(--secondary-text-color, #727272);
  }

  /* ==========================================================================
     Animations
     ========================================================================== */

  @keyframes genie-pulse {
    0%,
    100% {
      opacity: 1;
      transform: scale(1);
    }
    50% {
      opacity: 0.45;
      transform: scale(0.8);
    }
  }

  @keyframes genie-spin {
    from {
      transform: rotate(0deg);
    }
    to {
      transform: rotate(360deg);
    }
  }

  @keyframes genie-fade-in {
    from {
      opacity: 0;
      transform: translateY(-4px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .status-dot,
    .spinner,
    .status-pill,
    .assistant-banner,
    .error-banner,
    .empty-state {
      animation: none;
    }
  }

  /* ==========================================================================
     Responsive / Narrow Layout
     ========================================================================== */

  :host([narrow]) .header {
    flex-wrap: wrap;
    padding: 10px 14px;
    gap: 8px;
  }

  :host([narrow]) .header__title {
    font-size: 1.1rem;
  }

  :host([narrow]) .header__actions {
    width: 100%;
    justify-content: flex-end;
  }

  :host([narrow]) .prompt-bar {
    padding: 10px 14px;
  }

  :host([narrow]) .prompt-bar__composer {
    flex-direction: column;
    align-items: stretch;
    padding: 8px 10px;
    gap: 8px;
  }

  :host([narrow]) .prompt-bar__input {
    width: 100%;
    padding: 4px 2px;
  }

  :host([narrow]) .prompt-bar__controls {
    width: 100%;
    flex-wrap: wrap;
    justify-content: flex-end;
  }

  :host([narrow]) .prompt-bar__agent-select {
    flex: 1 1 120px;
    max-width: none;
  }

  :host([narrow]) .assistant-banner,
  :host([narrow]) .error-banner {
    padding: 10px 14px;
  }

  :host([narrow]) .canvas {
    padding: 14px;
  }

  :host([narrow]) .canvas--grid,
  :host([narrow]) .canvas--masonry {
    grid-template-columns: 1fr;
    gap: 12px;
  }

  :host([narrow]) .empty-state__card {
    padding: 28px 20px;
  }
`;

class GenieDashboardWsClient {
    constructor(connection) {
        this._connection = connection;
    }
    async get(entryId) {
        return this._connection.sendMessagePromise({
            type: "genie_dashboard/get",
            entry_id: entryId,
        });
    }
    async subscribe(entryId, onEvent) {
        return this._connection.subscribeMessage(onEvent, {
            type: "genie_dashboard/subscribe",
            entry_id: entryId,
        });
    }
    async prompt(entryId, prompt, agentId) {
        const payload = {
            type: "genie_dashboard/prompt",
            entry_id: entryId,
            prompt,
        };
        if (agentId) {
            payload.agent_id = agentId;
        }
        return this._connection.sendMessagePromise(payload);
    }
    async suggest(entryId, agentId) {
        const payload = {
            type: "genie_dashboard/suggest",
            entry_id: entryId,
        };
        if (agentId) {
            payload.agent_id = agentId;
        }
        return this._connection.sendMessagePromise(payload);
    }
    async undo(entryId) {
        const result = await this._connection.sendMessagePromise({
            type: "genie_dashboard/undo",
            entry_id: entryId,
        });
        return "state" in result ? result.state : result;
    }
    async redo(entryId) {
        const result = await this._connection.sendMessagePromise({
            type: "genie_dashboard/redo",
            entry_id: entryId,
        });
        return "state" in result ? result.state : result;
    }
    async listAgents() {
        const result = await this._connection.sendMessagePromise({
            type: "genie_dashboard/list_agents",
        });
        return result.agents ?? [];
    }
    async syncCardCatalog(cards) {
        await this._connection.sendMessagePromise({
            type: "genie_dashboard/sync_card_catalog",
            cards,
        });
    }
}

const CREATE_NEW_AGENT_VALUE = "__create_new_agent__";
const CREATE_AGENT_PATH = "/config/voice-assistants/assistants";
const ADD_ASSISTANT_POLL_INTERVAL_MS = 50;
const ADD_ASSISTANT_POLL_TIMEOUT_MS = 5000;
const PLACEHOLDER_ROTATION_MS = 4500;
const CARD_HIGHLIGHT_MS = 1800;
const VOICE_ASSISTANTS_PATH_PREFIX = "/config/voice-assistants";
const SHADOW_SEARCH_SKIP_TAGS = new Set([
    "HA-SIDEBAR",
    "GENIE-DASHBOARD-PANEL",
    "SCRIPT",
    "STYLE",
    "SVG",
]);
let activeAddAssistantTimer = null;
function findElementDeep(root, tagName, maxVisited = 2000) {
    const targetTag = tagName.toUpperCase();
    const queue = [root];
    let visited = 0;
    while (queue.length > 0 && visited < maxVisited) {
        const current = queue.shift();
        if (current instanceof HTMLElement) {
            visited += 1;
            if (current.tagName === targetTag && current.isConnected) {
                return current;
            }
            if (SHADOW_SEARCH_SKIP_TAGS.has(current.tagName)) {
                continue;
            }
            if (current.shadowRoot) {
                queue.push(current.shadowRoot);
            }
        }
        const children = current.children;
        for (let i = 0; i < children.length; i += 1) {
            const child = children[i];
            if (child instanceof HTMLElement) {
                if (child.tagName === targetTag && child.isConnected) {
                    return child;
                }
                if (!SHADOW_SEARCH_SKIP_TAGS.has(child.tagName)) {
                    queue.push(child);
                }
            }
        }
    }
    return null;
}
function tryTriggerAddAssistant(root = document) {
    const startNode = root.querySelector("home-assistant") ?? root;
    const assistPref = findElementDeep(startNode, "assist-pref");
    if (!assistPref) {
        return false;
    }
    const addButton = assistPref.shadowRoot?.querySelector(".add") ??
        assistPref.querySelector(".add");
    if (addButton) {
        try {
            addButton.click();
        }
        catch {
            // Leave the user on the Voice Assistants page if triggering fails.
        }
        return true;
    }
    const maybeAssistPref = assistPref;
    if ((assistPref.shadowRoot?.childElementCount ?? 0) > 0 &&
        typeof maybeAssistPref._addPipeline === "function") {
        try {
            maybeAssistPref._addPipeline();
        }
        catch {
            // Leave the user on the Voice Assistants page if triggering fails.
        }
        return true;
    }
    return false;
}
function cancelPendingAddAssistantDialog() {
    if (activeAddAssistantTimer !== null) {
        clearTimeout(activeAddAssistantTimer);
        activeAddAssistantTimer = null;
    }
}
function scheduleOpenAddAssistantDialog(root = document, options) {
    cancelPendingAddAssistantDialog();
    const intervalMs = options?.intervalMs ?? ADD_ASSISTANT_POLL_INTERVAL_MS;
    const timeoutMs = options?.timeoutMs ?? ADD_ASSISTANT_POLL_TIMEOUT_MS;
    const deadline = Date.now() + timeoutMs;
    const attempt = () => {
        activeAddAssistantTimer = null;
        if (!window.location.pathname.startsWith(VOICE_ASSISTANTS_PATH_PREFIX)) {
            return;
        }
        if (tryTriggerAddAssistant(root)) {
            return;
        }
        if (Date.now() >= deadline) {
            return;
        }
        activeAddAssistantTimer = setTimeout(attempt, intervalMs);
    };
    activeAddAssistantTimer = setTimeout(attempt, intervalMs);
}
const EXAMPLE_PLACEHOLDERS = [
    "Add a card for the Master Bedroom that includes the satellite",
    "Show living room lights and climate controls",
    "Summarize all offline or low-battery sensors",
    "Create an energy overview with solar and battery cards",
    "Build a compact security summary for doors and locks",
];
function extractErrorMessage(err, fallback) {
    if (err instanceof Error && err.message) {
        return err.message;
    }
    if (err &&
        typeof err === "object" &&
        "message" in err &&
        typeof err.message === "string" &&
        err.message.trim()) {
        return err.message;
    }
    if (typeof err === "string" && err.trim()) {
        return err.trim();
    }
    return fallback;
}
function isFullWidthCard(card) {
    const type = typeof card.type === "string" ? card.type.trim().toLowerCase() : "";
    if (type === "heading" || type === "custom:mushroom-title-card") {
        return true;
    }
    if (type === "custom:bubble-card") {
        const subType = typeof card.card_type === "string"
            ? card.card_type.trim().toLowerCase()
            : "";
        return subType === "separator";
    }
    return false;
}
function createEmptyState(entryId, title) {
    return {
        entry_id: entryId,
        title,
        icon: "mdi:magic-staff",
        url_path: "",
        cards: [],
        layout: { type: "masonry" },
        revision_index: -1,
        revision_count: 0,
        can_undo: false,
        can_redo: false,
        busy: false,
        last_assistant_message: null,
        default_agent_id: null,
    };
}
let GenieDashboardPanel = class GenieDashboardPanel extends i {
    constructor() {
        super(...arguments);
        this.narrow = false;
        this._state = null;
        this._agents = [];
        this._selectedAgentId = "";
        this._promptText = "";
        this._placeholderIndex = 0;
        this._inputFocused = false;
        this._localBusy = false;
        this._suggesting = false;
        this._statusMessage = "";
        this._assistantMessage = null;
        this._bannerDismissed = false;
        this._bannerCollapsed = false;
        this._errorMessage = null;
        this._highlightedIndices = new Set();
        this._client = null;
        this._clientConnection = null;
        this._activeEntryId = null;
        this._unsubscribe = null;
        this._placeholderTimer = null;
        this._highlightTimers = new Map();
        this._initVersion = 0;
    }
    static { this.styles = panelStyles; }
    connectedCallback() {
        super.connectedCallback();
        this._startPlaceholderRotation();
        this._syncConnection();
    }
    disconnectedCallback() {
        this._initVersion += 1;
        this._stopPlaceholderRotation();
        this._clearHighlightTimers();
        this._teardownSubscription();
        super.disconnectedCallback();
    }
    updated(changedProperties) {
        super.updated(changedProperties);
        if (changedProperties.has("hass") || changedProperties.has("panel")) {
            this._syncConnection();
        }
        const select = this.shadowRoot?.querySelector("select.prompt-bar__agent-select");
        if (select && select.value !== this._selectedAgentId) {
            select.value = this._selectedAgentId;
        }
    }
    get _entryId() {
        return this.panel?.config?.entry_id ?? "";
    }
    get _title() {
        return (this._state?.title ||
            this.panel?.config?.title ||
            this.panel?.title ||
            "Genie Dashboard");
    }
    get _isBusy() {
        return Boolean(this._state?.busy || this._localBusy || this._suggesting);
    }
    _startPlaceholderRotation() {
        if (this._placeholderTimer !== null) {
            return;
        }
        this._placeholderTimer = setInterval(() => {
            if (!this._inputFocused && this._promptText.length === 0) {
                this._placeholderIndex =
                    (this._placeholderIndex + 1) % EXAMPLE_PLACEHOLDERS.length;
            }
        }, PLACEHOLDER_ROTATION_MS);
    }
    _stopPlaceholderRotation() {
        if (this._placeholderTimer !== null) {
            clearInterval(this._placeholderTimer);
            this._placeholderTimer = null;
        }
    }
    _clearHighlightTimers() {
        for (const timer of this._highlightTimers.values()) {
            clearTimeout(timer);
        }
        this._highlightTimers.clear();
        if (this._highlightedIndices.size > 0) {
            this._highlightedIndices = new Set();
        }
    }
    _markCardHighlighted(index) {
        const existing = this._highlightTimers.get(index);
        if (existing !== undefined) {
            clearTimeout(existing);
        }
        const next = new Set(this._highlightedIndices);
        next.add(index);
        this._highlightedIndices = next;
        const timer = setTimeout(() => {
            this._highlightTimers.delete(index);
            const updated = new Set(this._highlightedIndices);
            updated.delete(index);
            this._highlightedIndices = updated;
        }, CARD_HIGHLIGHT_MS);
        this._highlightTimers.set(index, timer);
    }
    _teardownSubscription() {
        const unsub = this._unsubscribe;
        this._unsubscribe = null;
        this._activeEntryId = null;
        if (unsub) {
            try {
                void Promise.resolve(unsub()).catch(() => {
                    // Ignore teardown errors on already-closed connections.
                });
            }
            catch {
                // Ignore synchronous teardown errors.
            }
        }
    }
    _syncConnection() {
        const connection = this.hass?.connection;
        const entryId = this._entryId;
        if (!connection || !entryId || !this.isConnected) {
            return;
        }
        if (this._clientConnection === connection &&
            this._activeEntryId === entryId) {
            return;
        }
        this._teardownSubscription();
        this._clientConnection = connection;
        this._client = new GenieDashboardWsClient(connection);
        this._activeEntryId = entryId;
        const initVersion = ++this._initVersion;
        void this._initialize(entryId, initVersion);
    }
    async _initialize(entryId, initVersion) {
        const client = this._client;
        if (!client) {
            return;
        }
        const [stateResult, agentsResult] = await Promise.allSettled([
            client.get(entryId),
            client.listAgents(),
        ]);
        // Refresh the live custom card catalog on every panel load (best-effort).
        void this._syncCardCatalog(client, initVersion);
        if (initVersion !== this._initVersion || !this.isConnected) {
            return;
        }
        if (stateResult.status === "fulfilled") {
            this._applyDashboardState(stateResult.value, { syncBanner: true });
            this._errorMessage = null;
        }
        else {
            this._errorMessage = extractErrorMessage(stateResult.reason, "Failed to load dashboard state.");
        }
        if (agentsResult.status === "fulfilled") {
            this._agents = agentsResult.value;
            this._selectInitialAgent(agentsResult.value, stateResult.status === "fulfilled"
                ? stateResult.value.default_agent_id
                : null);
        }
        try {
            const unsub = await client.subscribe(entryId, (event) => {
                if (initVersion !== this._initVersion || !this.isConnected) {
                    return;
                }
                this._handleWsEvent(event);
            });
            if (initVersion !== this._initVersion || !this.isConnected) {
                void Promise.resolve(unsub()).catch(() => { });
                return;
            }
            this._unsubscribe = unsub;
        }
        catch (err) {
            if (initVersion !== this._initVersion || !this.isConnected) {
                return;
            }
            this._errorMessage = extractErrorMessage(err, "Failed to subscribe to live dashboard updates.");
        }
    }
    async _syncCardCatalog(client, initVersion) {
        try {
            const catalog = await collectFrontendCardCatalog(this.hass);
            if (catalog.length === 0 ||
                initVersion !== this._initVersion ||
                !this.isConnected) {
                return;
            }
            await client.syncCardCatalog(catalog);
        }
        catch {
            // Best-effort live schema sync; never block panel loading.
        }
    }
    _selectInitialAgent(agents, dashboardDefaultAgentId) {
        if (this._selectedAgentId &&
            agents.some((a) => a.agent_id === this._selectedAgentId)) {
            return;
        }
        if (dashboardDefaultAgentId &&
            agents.some((a) => a.agent_id === dashboardDefaultAgentId)) {
            this._selectedAgentId = dashboardDefaultAgentId;
            return;
        }
        const defaultAgent = agents.find((a) => a.is_default);
        if (defaultAgent) {
            this._selectedAgentId = defaultAgent.agent_id;
            return;
        }
        this._selectedAgentId = agents[0]?.agent_id ?? "";
    }
    _applyDashboardState(nextState, options) {
        this._state = nextState;
        if (!nextState.busy) {
            this._localBusy = false;
            this._statusMessage = "";
        }
        if (options?.assistantMessage !== undefined) {
            if (options.assistantMessage) {
                this._assistantMessage = options.assistantMessage;
                this._bannerDismissed = false;
            }
        }
        else if (options?.syncBanner) {
            this._assistantMessage = nextState.last_assistant_message ?? null;
            this._bannerDismissed = false;
        }
    }
    _handleWsEvent(event) {
        switch (event.type) {
            case "status": {
                this._statusMessage = event.message;
                this._localBusy = event.busy;
                if (this._state) {
                    this._state = { ...this._state, busy: event.busy };
                }
                break;
            }
            case "message": {
                this._assistantMessage = event.text;
                this._bannerDismissed = false;
                break;
            }
            case "card_added": {
                const base = this._state ?? createEmptyState(this._entryId, this._title);
                const cards = [...base.cards];
                const insertAt = Math.max(0, Math.min(event.index, cards.length));
                cards.splice(insertAt, 0, event.card);
                this._state = { ...base, cards };
                this._markCardHighlighted(insertAt);
                break;
            }
            case "card_updated": {
                const base = this._state ?? createEmptyState(this._entryId, this._title);
                const cards = [...base.cards];
                if (event.index >= 0 && event.index < cards.length) {
                    cards[event.index] = event.card;
                    this._state = { ...base, cards };
                    this._markCardHighlighted(event.index);
                }
                else if (event.index === cards.length) {
                    cards.push(event.card);
                    this._state = { ...base, cards };
                    this._markCardHighlighted(event.index);
                }
                break;
            }
            case "cards_replaced": {
                const base = this._state ?? createEmptyState(this._entryId, this._title);
                this._clearHighlightTimers();
                this._state = {
                    ...base,
                    cards: [...event.cards],
                    layout: event.layout,
                    revision_index: event.revision_index,
                    revision_count: event.revision_count,
                    can_undo: event.can_undo,
                    can_redo: event.can_redo,
                };
                break;
            }
            case "done": {
                this._localBusy = false;
                this._statusMessage = "";
                this._errorMessage = null;
                this._applyDashboardState(event.state, {
                    assistantMessage: event.assistant_message || event.state.last_assistant_message,
                });
                break;
            }
            case "error": {
                this._localBusy = false;
                this._statusMessage = "";
                if (this._state) {
                    this._state = { ...this._state, busy: false };
                }
                this._errorMessage = event.message || `Error: ${event.code}`;
                break;
            }
        }
    }
    _handlePromptInput(event) {
        const target = event.target;
        this._promptText = target.value;
    }
    _handlePromptFocus() {
        this._inputFocused = true;
    }
    _handlePromptBlur() {
        this._inputFocused = false;
    }
    _handlePromptKeyDown(event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            void this._submitPrompt();
        }
    }
    _handleSubmit(event) {
        event.preventDefault();
        void this._submitPrompt();
    }
    async _submitPrompt() {
        const prompt = this._promptText.trim();
        if (!prompt || this._isBusy || !this._client || !this._entryId) {
            return;
        }
        this._localBusy = true;
        this._statusMessage = "Thinking...";
        this._errorMessage = null;
        try {
            const response = await this._client.prompt(this._entryId, prompt, this._selectedAgentId || undefined);
            this._promptText = "";
            this._applyDashboardState(response.state, {
                assistantMessage: response.assistant_message,
            });
        }
        catch (err) {
            this._errorMessage = extractErrorMessage(err, "Failed to process prompt.");
        }
        finally {
            this._localBusy = false;
            this._statusMessage = "";
        }
    }
    async _handleSuggest() {
        if (this._isBusy || !this._client || !this._entryId) {
            return;
        }
        this._suggesting = true;
        this._statusMessage = "Generating suggestion...";
        this._errorMessage = null;
        try {
            const response = await this._client.suggest(this._entryId, this._selectedAgentId || undefined);
            if (response.suggestion) {
                this._promptText = response.suggestion;
            }
        }
        catch (err) {
            this._errorMessage = extractErrorMessage(err, "Failed to generate suggestion.");
        }
        finally {
            this._suggesting = false;
            this._statusMessage = "";
        }
    }
    async _handleUndo() {
        if (this._isBusy ||
            !this._state?.can_undo ||
            !this._client ||
            !this._entryId) {
            return;
        }
        this._localBusy = true;
        this._statusMessage = "Undoing...";
        this._errorMessage = null;
        try {
            const nextState = await this._client.undo(this._entryId);
            this._applyDashboardState(nextState, { syncBanner: true });
        }
        catch (err) {
            this._errorMessage = extractErrorMessage(err, "Failed to undo.");
        }
        finally {
            this._localBusy = false;
            this._statusMessage = "";
        }
    }
    async _handleRedo() {
        if (this._isBusy ||
            !this._state?.can_redo ||
            !this._client ||
            !this._entryId) {
            return;
        }
        this._localBusy = true;
        this._statusMessage = "Redoing...";
        this._errorMessage = null;
        try {
            const nextState = await this._client.redo(this._entryId);
            this._applyDashboardState(nextState, { syncBanner: true });
        }
        catch (err) {
            this._errorMessage = extractErrorMessage(err, "Failed to redo.");
        }
        finally {
            this._localBusy = false;
            this._statusMessage = "";
        }
    }
    _handleAgentChange(event) {
        const target = event.target;
        if (target.value === CREATE_NEW_AGENT_VALUE) {
            // Restore the dropdown to the previous agent selection before navigating.
            target.value = this._selectedAgentId;
            window.history.pushState(null, "", CREATE_AGENT_PATH);
            window.dispatchEvent(new Event("location-changed"));
            scheduleOpenAddAssistantDialog();
            return;
        }
        this._selectedAgentId = target.value;
    }
    _handleToggleBannerCollapse() {
        this._bannerCollapsed = !this._bannerCollapsed;
    }
    _handleDismissBanner() {
        this._bannerDismissed = true;
    }
    _handleDismissError() {
        this._errorMessage = null;
    }
    _formatRevisionLabel(state) {
        if (!state || state.revision_count === 0) {
            return "0 revisions";
        }
        const current = state.revision_index + 1;
        return `Rev ${current}/${state.revision_count}`;
    }
    _renderCanvasContent(cards, canUndo) {
        if (cards.length === 0) {
            return b `
        <div class="empty-state">
          <div class="empty-state__card">
            <div class="empty-state__icon" aria-hidden="true">✦</div>
            <h2 class="empty-state__title">${this._title}</h2>
            <p class="empty-state__subtitle">
              Describe the cards you want in the prompt bar above, or click
              <strong>Suggest</strong> for an idea based on your Home Assistant
              entities.
            </p>
          </div>
        </div>
      `;
        }
        return cards.map((card, index) => b `
        <genie-card-boundary
          .hass=${this.hass}
          .config=${card}
          .canUndo=${canUndo}
          ?highlighted=${this._highlightedIndices.has(index)}
          ?full-width=${isFullWidthCard(card)}
        ></genie-card-boundary>
      `);
    }
    render() {
        const busy = this._isBusy;
        const canUndo = Boolean(this._state?.can_undo) && !busy;
        const canRedo = Boolean(this._state?.can_redo) && !busy;
        const cards = this._state?.cards ?? [];
        const layout = this._state?.layout ?? { type: "masonry" };
        const isGrid = cards.length > 0 && layout.type === "grid";
        const columns = layout.columns ?? layout.max_columns ?? 2;
        const canvasClass = cards.length === 0
            ? "canvas"
            : isGrid
                ? "canvas canvas--grid"
                : "canvas canvas--masonry";
        const canvasStyle = isGrid ? `--genie-columns: ${columns}` : "";
        const placeholder = EXAMPLE_PLACEHOLDERS[this._placeholderIndex % EXAMPLE_PLACEHOLDERS.length];
        const showBanner = Boolean(this._assistantMessage && !this._bannerDismissed);
        const statusText = this._statusMessage || "Working...";
        return b `
      <div class="shell">
        <header class="header">
          <div class="header__left">
            <h1 class="header__title">${this._title}</h1>
            ${busy
            ? b `
                  <span class="status-pill" role="status" aria-live="polite">
                    <span class="status-dot" aria-hidden="true"></span>
                    <span>${statusText}</span>
                  </span>
                `
            : A}
          </div>

          <div class="header__actions">
            <span
              class="revision-badge"
              title="Dashboard revision history"
              data-revision-count=${this._state?.revision_count ?? 0}
            >
              ${this._formatRevisionLabel(this._state)}
            </span>
            <button
              type="button"
              class="btn"
              data-action="undo"
              aria-label="Undo"
              ?disabled=${!canUndo}
              @click=${this._handleUndo}
            >
              ↺ Undo
            </button>
            <button
              type="button"
              class="btn"
              data-action="redo"
              aria-label="Redo"
              ?disabled=${!canRedo}
              @click=${this._handleRedo}
            >
              Redo ↻
            </button>
          </div>
        </header>

        <form class="prompt-bar" @submit=${this._handleSubmit}>
          <div class="prompt-bar__composer">
            <textarea
              class="prompt-bar__input"
              rows="1"
              aria-label="Dashboard prompt"
              .value=${this._promptText}
              placeholder=${placeholder}
              ?disabled=${busy}
              @input=${this._handlePromptInput}
              @focus=${this._handlePromptFocus}
              @blur=${this._handlePromptBlur}
              @keydown=${this._handlePromptKeyDown}
            ></textarea>

            <div class="prompt-bar__controls">
              <button
                type="button"
                class="prompt-bar__suggest ${this._suggesting
            ? "prompt-bar__suggest--loading"
            : ""}"
                data-action="suggest"
                title="Suggest a prompt for this dashboard"
                ?disabled=${busy}
                @click=${this._handleSuggest}
              >
                ${this._suggesting
            ? b `<span class="spinner" aria-hidden="true"></span>`
            : b `<span aria-hidden="true">✦</span>`}
                <span>Suggest</span>
              </button>

              <select
                class="prompt-bar__agent-select"
                aria-label="Conversation Agent"
                .value=${this._selectedAgentId}
                ?disabled=${busy}
                @change=${this._handleAgentChange}
              >
                ${this._agents.length === 0
            ? b `<option value="">Default Agent</option>`
            : this._agents.map((agent) => b `
                        <option
                          value=${agent.agent_id}
                          ?selected=${agent.agent_id === this._selectedAgentId}
                        >
                          ${agent.name}
                        </option>
                      `)}
                <option disabled value="__divider__">──────────</option>
                <option value=${CREATE_NEW_AGENT_VALUE}>
                  + Create new agent...
                </option>
              </select>

              <button
                type="submit"
                class="prompt-bar__submit"
                data-action="submit"
                ?disabled=${busy || !this._promptText.trim()}
              >
                ${busy && !this._suggesting
            ? b `<span class="spinner" aria-hidden="true"></span>`
            : A}
                <span>Send</span>
              </button>
            </div>
          </div>
        </form>

        ${showBanner
            ? b `
              <div class="assistant-banner" role="status">
                <div class="assistant-banner__content">
                  <p
                    class="assistant-banner__text ${this._bannerCollapsed
                ? "assistant-banner__text--collapsed"
                : ""}"
                  >
                    ${this._assistantMessage}
                  </p>
                </div>
                <div class="assistant-banner__actions">
                  <button
                    type="button"
                    data-action="toggle-banner"
                    aria-label=${this._bannerCollapsed
                ? "Expand message"
                : "Collapse message"}
                    @click=${this._handleToggleBannerCollapse}
                  >
                    ${this._bannerCollapsed ? "Expand" : "Collapse"}
                  </button>
                  <button
                    type="button"
                    data-action="dismiss-banner"
                    aria-label="Dismiss message"
                    @click=${this._handleDismissBanner}
                  >
                    ×
                  </button>
                </div>
              </div>
            `
            : A}
        ${this._errorMessage
            ? b `
              <div class="error-banner" role="alert">
                <p class="error-banner__text">${this._errorMessage}</p>
                <button
                  type="button"
                  class="error-banner__dismiss"
                  data-action="dismiss-error"
                  aria-label="Dismiss error"
                  @click=${this._handleDismissError}
                >
                  ×
                </button>
              </div>
            `
            : A}
      </div>

      <main
        class=${canvasClass}
        style=${canvasStyle}
        @genie-card-undo=${this._handleUndo}
      >
        ${this._renderCanvasContent(cards, canUndo)}
      </main>
    `;
    }
};
__decorate([
    n({ attribute: false })
], GenieDashboardPanel.prototype, "hass", void 0);
__decorate([
    n({ type: Boolean, reflect: true })
], GenieDashboardPanel.prototype, "narrow", void 0);
__decorate([
    n({ attribute: false })
], GenieDashboardPanel.prototype, "route", void 0);
__decorate([
    n({ attribute: false })
], GenieDashboardPanel.prototype, "panel", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_state", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_agents", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_selectedAgentId", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_promptText", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_placeholderIndex", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_inputFocused", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_localBusy", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_suggesting", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_statusMessage", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_assistantMessage", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_bannerDismissed", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_bannerCollapsed", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_errorMessage", void 0);
__decorate([
    r()
], GenieDashboardPanel.prototype, "_highlightedIndices", void 0);
GenieDashboardPanel = __decorate([
    t("genie-dashboard-panel")
], GenieDashboardPanel);

export { ADD_ASSISTANT_POLL_INTERVAL_MS, ADD_ASSISTANT_POLL_TIMEOUT_MS, CARD_HIGHLIGHT_MS, CREATE_AGENT_PATH, CREATE_NEW_AGENT_VALUE, EXAMPLE_PLACEHOLDERS, GenieDashboardPanel, PLACEHOLDER_ROTATION_MS, cancelPendingAddAssistantDialog, scheduleOpenAddAssistantDialog };
//# sourceMappingURL=genie-dashboard-panel.js.map
