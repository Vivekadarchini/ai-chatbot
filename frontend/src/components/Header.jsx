import React, { useEffect, useRef, useState } from 'react';
import {
  Check,
  Eraser,
  Globe,
  Menu,
  MoreVertical,
  PanelLeftOpen,
  Pencil,
  Pin,
  PinOff,
  Trash2,
} from 'lucide-react';

const LANGUAGE_OPTIONS = [
  { value: 'auto', label: 'Auto Detect' },
  { value: 'en', label: 'English' },
  { value: 'ta', label: 'தமிழ்' },
];

export default function Header({
  conversation,
  language,
  onChangeLanguage,
  sidebarCollapsed,
  onToggleSidebar,
  onOpenMobileSidebar,
  onRenameConversation,
  onTogglePinConversation,
  onClearMessages,
  onDeleteConversation,
}) {
  const [langOpen, setLangOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [renameDraft, setRenameDraft] = useState('');

  const langRef = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    const closeMenus = (e) => {
      if (langRef.current && !langRef.current.contains(e.target)) setLangOpen(false);
      if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false);
    };
    document.addEventListener('mousedown', closeMenus);
    return () => document.removeEventListener('mousedown', closeMenus);
  }, []);

  const currentLangLabel =
    LANGUAGE_OPTIONS.find((opt) => opt.value === language)?.label || 'Auto Detect';

  const startRename = () => {
    setMenuOpen(false);
    setRenameDraft(conversation?.title || 'New chat');
    setRenaming(true);
  };

  const commitRename = () => {
    if (conversation && renameDraft.trim()) {
      onRenameConversation(conversation.id, renameDraft.trim());
    }
    setRenaming(false);
  };

  return (
    <header className="flex h-[60px] shrink-0 items-center justify-between gap-2 border-b border-line bg-surface px-3.5 sm:px-6">
      {/* Left: sidebar toggle + current conversation title */}
      <div className="flex min-w-0 flex-1 items-center gap-2.5">
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          className="lg:hidden flex h-9 w-9 shrink-0 items-center justify-center rounded-[10px] text-ink hover:bg-primary-light hover:text-primary-deep transition-colors"
          aria-label="Open menu"
        >
          <Menu className="h-[18px] w-[18px]" />
        </button>

        {sidebarCollapsed && (
          <button
            type="button"
            onClick={onToggleSidebar}
            className="hidden lg:flex h-9 w-9 shrink-0 items-center justify-center rounded-[10px] text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
            aria-label="Open sidebar"
          >
            <PanelLeftOpen className="h-[18px] w-[18px]" />
          </button>
        )}

        {renaming ? (
          <input
            type="text"
            autoFocus
            value={renameDraft}
            onChange={(e) => setRenameDraft(e.target.value)}
            onBlur={commitRename}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commitRename();
              if (e.key === 'Escape') setRenaming(false);
            }}
            className="w-full max-w-[280px] rounded-[10px] border border-primary bg-surface px-2.5 py-1 text-[14.5px] font-medium text-ink focus:outline-none"
          />
        ) : (
          <h1 className="truncate text-[15px] sm:text-[15.5px] font-semibold tracking-tight text-ink">
            {conversation?.messages?.length ? conversation.title : 'EduAssist AI'}
          </h1>
        )}
      </div>

      {/* Right: language selector + three-dot conversation menu */}
      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
        <div className="relative" ref={langRef}>
          <button
            type="button"
            onClick={() => setLangOpen((prev) => !prev)}
            className="flex h-9 items-center gap-1.5 rounded-[11px] border border-line bg-surface px-2.5 sm:px-3 text-[12.5px] font-medium text-ink hover:border-primary/40 hover:bg-primary-light hover:text-primary-deep transition-colors"
            aria-label="Select language"
          >
            <Globe className="h-3.5 w-3.5 text-primary shrink-0" />
            <span className="max-w-[92px] truncate">{currentLangLabel}</span>
          </button>

          {langOpen && (
            <div className="absolute right-0 top-11 z-30 w-40 rounded-[12px] border border-line bg-surface p-1 shadow-soft">
              {LANGUAGE_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => {
                    onChangeLanguage(opt.value);
                    setLangOpen(false);
                  }}
                  className={`flex w-full items-center justify-between rounded-[8px] px-2.5 py-2 text-[13px] transition-colors ${
                    language === opt.value
                      ? 'bg-primary-selected text-primary-deep font-medium'
                      : 'text-ink hover:bg-primary-light'
                  }`}
                >
                  <span>{opt.label}</span>
                  {language === opt.value && <Check className="h-3.5 w-3.5 text-primary" />}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="relative" ref={menuRef}>
          <button
            type="button"
            onClick={() => setMenuOpen((prev) => !prev)}
            className="flex h-9 w-9 items-center justify-center rounded-[11px] text-muted hover:bg-primary-light hover:text-primary-deep transition-colors"
            aria-label="Chat options"
          >
            <MoreVertical className="h-[18px] w-[18px]" />
          </button>

          {menuOpen && conversation && (
            <div className="absolute right-0 top-11 z-30 w-44 rounded-[12px] border border-line bg-surface p-1 shadow-soft">
              <button
                type="button"
                onClick={startRename}
                className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 text-[13px] text-ink hover:bg-primary-light hover:text-primary-deep"
              >
                <Pencil className="h-3.5 w-3.5" />
                Rename chat
              </button>
              <button
                type="button"
                onClick={() => {
                  onTogglePinConversation(conversation.id);
                  setMenuOpen(false);
                }}
                className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 text-[13px] text-ink hover:bg-primary-light hover:text-primary-deep"
              >
                {conversation.pinned ? (
                  <>
                    <PinOff className="h-3.5 w-3.5" />
                    Unpin chat
                  </>
                ) : (
                  <>
                    <Pin className="h-3.5 w-3.5" />
                    Pin chat
                  </>
                )}
              </button>
              {conversation.messages.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    onClearMessages(conversation.id);
                    setMenuOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 text-[13px] text-ink hover:bg-primary-light hover:text-primary-deep"
                >
                  <Eraser className="h-3.5 w-3.5" />
                  Clear messages
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  onDeleteConversation(conversation.id);
                  setMenuOpen(false);
                }}
                className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-2 text-[13px] text-ink hover:bg-primary-light hover:text-primary-deep"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete chat
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
