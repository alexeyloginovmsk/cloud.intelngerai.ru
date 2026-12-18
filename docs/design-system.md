# IntelengerAI Workspace — UI guidelines

## Context and goals
IntelengerAI is a workspace for creative teams. The interface must prioritize design work, brand context and collaboration, with one full product experience for all organizations. The system should use compact navigation, clear hierarchy and restrained visual accents. The supplied Performer/AI and Oblex references informed consistency and interaction rules; the product retains its own graphite/cyan identity.

## Foundations and tokens
The shared foundations live in `static/css/tokens.css`. The workspace theme aliases live in `redesign.css` and `design-system.css`; the auth surface consumes the same foundational tokens. Components must use semantic properties rather than new literal colors.

| Foundation | Token or source | Value |
|---|---|---|
| Typography | --font-ui | Inter if installed, system sans-serif fallback |
| Type | --type-caption / label / body / control / section / title | 12 / 13 / 14 / 14 / 18 / 28 px |
| Weight | --weight-regular / medium / heading | 400 / 500 / 600 |
| Space | --space-1 / 2 / 3 / 4 / 5 / 6 / 8 | 4 / 8 / 12 / 16 / 20 / 24 / 32 px |
| Shape | --radius-control / card / dialog / pill | 10 / 14 / 16 / 999 px |
| Interaction | --duration-ui / panel | 150 / 200 ms |
| Targets | --control-size / --target-touch | 40 / 44 px |
| Palette | --canvas / surface / quiet / active | Main, card, quiet and selected surfaces |
| Text | --text / muted / accent / danger / success | Theme-aware text and status |
| Boundaries | --line / control-border / focus-ring | Structure, interactive control boundaries and focus |

Dark, light and system preferences must use the same structure and spacing. Icon fonts must be served from the application (including offline work); decorative icons must be hidden from assistive technology. The bundled Material Symbols Rounded subset is based on material-symbols 0.51.0, Apache-2.0, fixed at opsz 24, wght 400, FILL 0, GRAD 0; its license is in static/fonts. New icon names should be added to the subset before shipping.

## Components and states

### State contract
All interactive components must provide default, hover, keyboard focus, active and disabled states. An asynchronous action must expose loading and error states when applicable. Disabled elements must not trigger actions. Purely informational content has no hover, focus or active state; busy and error are only applicable when it fetches data. Pointer and touch should trigger the same action as keyboard activation.

| Component | Anatomy and default | Hover / active / focus | Disabled / loading / error | Responsive |
|---|---|---|---|---|
| Primary / secondary button | Action label, optional icon, control height and radius tokens | Surface or brightness change, pressed feedback, visible focus ring | Native disabled; prevent repeated submission while busy; show error near form | Wrap action groups; 44 px touch target |
| Navigation and menu | Icon, readable name, one active destination | Highlight active, show focus ring independently, Enter activates | Disabled current org marked with check; on loading keep navigation stable; failed load offers direct link | Collapsible sidebar and native section selector on mobile; long organization names truncate with accessible full name |
| Card / list row | Title, relevant metadata, optional action; card radius and consistent padding | Actionable rows use hover/focus; static cards don't imitate buttons | Loading status and genuine empty state; show retry or route on error | Wrap text, adaptive columns, no nested interactive controls |
| Input / select / textarea | Visible label, value, optional hint; contrast border | Focus ring, native keyboard editing and select behavior | Disabled/read-only distinct; native invalid state and textual error | Full available width; long values scroll or wrap; no placeholder-only labels |
| Settings / dialog | Named dialog, clear close action, visible section title | Keyboard focus on close at open; Esc closes; native modal focus trap | Loading region reports progress; error links to source | Sticky heading; independently scrollable content; a native section selector at narrow widths |
| Photo picker | Single avatar, file input with accessible label, upload action | Pointer/touch opens file picker; Tab and Enter operate native file control | Upload hidden until file chosen, invalid file disables save and gives reason, server performs definitive validation; submitting shows busy | Filename wraps; no duplicate avatar or raw oversized file field |
| Model status | Text plus colored dot | Actionable parent card is keyboard reachable | Checking, available, unavailable or unconfigured; never infer availability | Model IDs may wrap or truncate with full value accessible |
| AI Studio | Prompt, send/stop, model and context, history | Inputs keyboard editable; icon-only controls must have accessible names | Busy/stop controlled by actual request; error text is live | Context and artifacts stack on small screens; composer stays within viewport |

## Accessibility acceptance criteria
Target WCAG 2.2 AA. These are acceptance criteria, not a certification.
- Text contrast must be at least 4.5:1 for normal text and 3:1 for large text. Control borders and meaningful state indicators must achieve at least 3:1 against adjacent surface. Check both themes.
- Every interactive element must be reachable through Tab or its native composite control keyboard interaction. Focus indicator must remain visible and unobscured. Check Tab, Shift+Tab, Enter, Space and Escape with the sidebar, organization dialog and settings.
- Important states must have text or another non-color indicator. Model availability must not rely on the dot alone.
- Pointer targets must be at least 24 × 24 CSS px or have compliant spacing; use 44 px touch controls where possible.
- At 320 CSS px and 200% zoom content must reflow without horizontal page scroll (except essential content such as code previews). Long organization and project names must not overlap controls.
- Errors must be announced or associated with the relevant field. Loading must preserve the layout and must expose a status; reduced-motion mode must suppress nonessential animation.
- Page structure must retain landmarks and named dialogs. Check accessible names and focus using a screen reader before release.

## Content and tone
Labels must describe an action or a destination. Use «Добавить фото», «Сохранить изменения», «Пригласить участника». Use «Нет активных приглашений» instead of fabricated examples. Use Russian role names consistently. A single status should be shown once in context.

## Anti-patterns and migration notes
- Must not show Lite/full selectors or edition badges in client UI. All existing organizations upgrade via 0009; server-only edition policy stays reserved for future use.
- Must not replicate another application's visual identity, introduce XP, filler labels, redundant breadcrumbs, or duplicate avatars.
- Must not introduce unlabelled icon actions, low-contrast outlines, or a color-only error.
- Should reuse tokens and native controls; over time migrate older workspace.css declarations rather than adding conflicting per-page overrides.
- Reference extraction reported 40 links, 25 cards, 19 buttons, 7 lists and 2 navigation groups for Performer/AI, and 24 buttons, 19 links, 2 inputs, 2 cards, 1 navigation for Oblex. These are reference-page densities, not IntelengerAI requirements. Audit actual screens with real, empty and long-content data.

## QA checklist
- [ ] Register and create, switch and join organizations with no edition selector.
- [ ] Verify owner and member access, legacy edition request denial, and migration from Lite with existing data.
- [ ] Inspect Overview, Studio, Projects, Brandbooks, Materials, Team, Integrations, About and settings in both themes.
- [ ] Check 320/390 px, tablet, desktop and 200% zoom, narrow dialogs and long labels.
- [ ] Test keyboard navigation, focus restoration, upload validation, loading and errors, and reduced motion.
- [ ] Test screen reader and full WCAG AA contrast/zoom, including custom user content.
- [ ] Block external asset requests and verify local icons.
- [ ] Run Python tests, browser smoke and PostgreSQL migration/startup checks.
