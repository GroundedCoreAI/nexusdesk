# Shared components

存放跨业务复用的 UI 组件，业务规则留在 features。

## Shared console styles

Visual values live in `src/styles/tokens.css`. The shared Ant Design theme in `src/styles/theme.ts` mirrors the button colors that Ant Design needs as literals.

- Use Ant Design `Button` for standard actions. Existing native controls use `button-primary`, `button-choice`, or text button styles according to their role.
- Use `Panel` for a section with a heading. Existing custom cards can use `ui-card-surface`, `ui-card-interactive`, or `ui-card-metric` for their shared appearance.
- Use `SearchField` for independent search inputs. Pass `onSearch` for explicit submission, or `onChange` for live filtering. `ui-filterbar` handles responsive filter layout.
- Use `StatusLabel` for business states. The feature supplies the translated label and can override the shared tone when its domain uses a state code differently.

Module styles own layout and module-specific content. When migrating a control, remove the superseded module rules for its appearance and check its normal, hover, focus, and disabled states where applicable.
