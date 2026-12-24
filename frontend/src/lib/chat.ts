/**
 * Whether the site offers the chat. It needs the assistant service, which the free hosting leaves
 * out, so built sites have it off unless VITE_CHAT_ENABLED=true. In development it's on unless "false".
 */
const setting = import.meta.env.VITE_CHAT_ENABLED as string | undefined;

export const CHAT_ENABLED = setting ? setting === "true" : import.meta.env.DEV;
