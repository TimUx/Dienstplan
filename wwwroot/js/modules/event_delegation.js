// ============================================================================
// CENTRAL EVENT DELEGATION - maps [data-action] elements to their handlers
// ============================================================================

const VALUE_CONTROL_TAGS = new Set(['INPUT', 'SELECT', 'TEXTAREA']);
const BUTTON_INPUT_TYPES = new Set(['button', 'submit', 'reset', 'image']);

/** Controls whose action depends on a chosen value react to `change`, not `click`. */
function isValueControl(el) {
    return VALUE_CONTROL_TAGS.has(el.tagName) && !BUTTON_INPUT_TYPES.has(el.type);
}

/**
 * Register the delegated listeners once on `root`, so they also cover partials
 * that are loaded later.
 *
 * @param {Document|Element} root
 * @param {Object<string, Function>} actionMap action name -> handler(el, event)
 * @param {Function} [afterActivate] called after a click/keyboard activation
 */
export function initActionDelegation(root, actionMap, afterActivate = () => {}) {
    function findHandler(el) {
        const handler = actionMap[el.dataset.action];
        if (!handler) console.warn(`No handler for action: ${el.dataset.action}`);
        return handler;
    }

    function activate(el, event) {
        const handler = findHandler(el);
        if (!handler) return;
        event.preventDefault();
        handler(el, event);
        afterActivate();
    }

    root.addEventListener('click', (event) => {
        const el = event.target.closest('[data-action]');
        if (!el || isValueControl(el)) return;
        activate(el, event);
    });

    root.addEventListener('change', (event) => {
        const el = event.target;
        if (!el.dataset?.action || !isValueControl(el)) return;
        findHandler(el)?.(el, event);
    });

    // Native buttons already turn Enter/Space into a click; role="button" elements do not.
    root.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        const el = event.target;
        if (event.repeat || !el.dataset?.action || el.getAttribute('role') !== 'button') return;
        activate(el, event);
    });
}
