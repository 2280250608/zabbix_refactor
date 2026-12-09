import { jsx as e, jsxs as t } from "react/jsx-runtime";
import { useEffect as n, useLayoutEffect as r, useRef as i, useState as a } from "react";
import { createPortal as o } from "react-dom";
// shared/components/Icon.tsx
var s = {
	dashboard: "▦",
	vehicles: "▣",
	alerts: "◉",
	history: "◷",
	startup: "↻",
	fleet: "F",
	menu: "☰",
	refresh: "↻",
	search: "⌕",
	plus: "+"
};
function c({ name: t, glyph: n, className: r }) {
	let i = ["ui-icon", r].filter(Boolean).join(" ");
	return /* @__PURE__ */ e("span", {
		className: i,
		"aria-hidden": "true",
		children: n ?? s[t]
	});
}
// shared/components/Metric.tsx
function l({ label: n, value: r, tone: i, icon: a, hint: o, breakdown: s, secondary: c, formatValue: l = String, className: u }) {
	let d = [
		"metric-card",
		`metric-card--${i}`,
		u
	].filter(Boolean).join(" ");
	return /* @__PURE__ */ t("article", {
		className: d,
		children: [
			/* @__PURE__ */ t("div", {
				className: "metric-card__top",
				children: [/* @__PURE__ */ e("span", { children: n }), /* @__PURE__ */ e("span", {
					className: "metric-card__icon",
					children: a
				})]
			}),
			/* @__PURE__ */ e("strong", {
				className: "metric-card__value",
				dir: "ltr",
				children: l(r)
			}),
			/* @__PURE__ */ t("div", {
				className: "metric-card__details",
				children: [c && c.value > 0 && /* @__PURE__ */ t("div", {
					className: "metric-card__secondary",
					children: [/* @__PURE__ */ e("span", { children: c.label }), /* @__PURE__ */ e("b", { children: l(c.value) })]
				}), s?.length ? /* @__PURE__ */ e("div", {
					className: "metric-card__breakdown",
					children: s.map((n) => /* @__PURE__ */ t("span", { children: [
						n.label,
						": ",
						/* @__PURE__ */ e("b", { children: l(n.value) })
					] }, n.label))
				}) : o ? /* @__PURE__ */ e("span", {
					className: "metric-card__hint",
					children: o
				}) : null]
			})
		]
	});
}
// shared/components/StatusBadge.tsx
function u({ label: n, tone: r = "neutral" }) {
	return /* @__PURE__ */ t("span", {
		className: `status-badge status-badge--${r}`,
		children: [/* @__PURE__ */ e("span", {
			className: "status-badge__dot",
			"aria-hidden": "true"
		}), n]
	});
}
// shared/components/DataGrid/ColumnFilter.tsx
function d({ label: s, options: c, selected: l, onChange: u, ariaLabel: d, selectAllLabel: f = "Select all", clearFilterLabel: p = "Clear filter", emptyLabel: m = "No options available", closeLabel: h = "Close", direction: g = "ltr" }) {
	let [_, v] = a(!1), [y, b] = a({
		top: 0,
		left: 0
	}), x = i(null), S = i(null), C = i(null);
	return r(() => {
		if (!_) return;
		let e = () => {
			let e = S.current?.getBoundingClientRect();
			if (!e) return;
			let t = Math.min(C.current?.offsetHeight || 310, 310), n = window.innerHeight - e.bottom, r = n < t + 7 && e.top > n ? Math.max(8, e.top - t - 7) : Math.min(e.bottom + 7, window.innerHeight - t - 8), i = Math.max(8, Math.min(e.right - 220, window.innerWidth - 228));
			b({
				top: r,
				left: i
			});
		};
		return e(), window.addEventListener("resize", e), window.addEventListener("scroll", e, !0), () => {
			window.removeEventListener("resize", e), window.removeEventListener("scroll", e, !0);
		};
	}, [_, c.length]), n(() => {
		if (!_) return;
		let e = (e) => {
			let t = e.target;
			!x.current?.contains(t) && !C.current?.contains(t) && v(!1);
		}, t = (e) => {
			e.key === "Escape" && v(!1);
		};
		return document.addEventListener("pointerdown", e), document.addEventListener("keydown", t), () => {
			document.removeEventListener("pointerdown", e), document.removeEventListener("keydown", t);
		};
	}, [_]), /* @__PURE__ */ t("span", {
		ref: x,
		className: "excel-filter",
		children: [/* @__PURE__ */ t("button", {
			ref: S,
			type: "button",
			className: `excel-filter__trigger ${l.length ? "is-filtered" : ""}`,
			"aria-label": d || `Filter ${s}`,
			"aria-expanded": _,
			onClick: () => v((e) => !e),
			children: [/* @__PURE__ */ e("span", {
				"aria-hidden": "true",
				children: "▼"
			}), l.length > 0 && /* @__PURE__ */ e("small", { children: l.length })]
		}), _ && o(/* @__PURE__ */ t("span", {
			ref: C,
			dir: g,
			className: "excel-filter__menu",
			style: {
				top: y.top,
				left: y.left
			},
			onClick: (e) => e.stopPropagation(),
			children: [
				/* @__PURE__ */ t("span", {
					className: "excel-filter__actions",
					children: [/* @__PURE__ */ e("button", {
						type: "button",
						onClick: () => u([...c]),
						children: f
					}), /* @__PURE__ */ e("button", {
						type: "button",
						onClick: () => u([]),
						children: p
					})]
				}),
				/* @__PURE__ */ t("span", {
					className: "excel-filter__options",
					children: [c.map((n) => /* @__PURE__ */ t("label", { children: [/* @__PURE__ */ e("input", {
						type: "checkbox",
						checked: l.includes(n),
						onChange: (e) => {
							u(e.target.checked ? [...l, n] : l.filter((e) => e !== n));
						}
					}), /* @__PURE__ */ e("span", {
						dir: "auto",
						children: n
					})] }, n)), !c.length && /* @__PURE__ */ e("small", { children: m })]
				}),
				/* @__PURE__ */ e("button", {
					type: "button",
					className: "excel-filter__close",
					onClick: () => v(!1),
					children: h
				})
			]
		}), document.body)]
	});
}
// shared/components/DataGrid/DataGrid.tsx
function f({ children: n, hasActiveFilters: r, onClearFilters: i, clearFiltersLabel: a = "Clear all filters", direction: o = "ltr" }) {
	return /* @__PURE__ */ t("section", {
		className: "data-grid",
		dir: o,
		children: [/* @__PURE__ */ e("div", {
			className: "data-grid__header",
			children: /* @__PURE__ */ e("button", {
				type: "button",
				className: "data-grid__clear-filters",
				onClick: i,
				disabled: !r,
				children: a
			})
		}), /* @__PURE__ */ e("div", {
			className: "data-grid__content",
			children: n
		})]
	});
}
export { d as ColumnFilter, f as DataGrid, c as Icon, l as Metric, u as StatusBadge };
