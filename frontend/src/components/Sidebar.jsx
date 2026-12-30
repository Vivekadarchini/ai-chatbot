import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  HelpCircle,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  Pin,
  PinOff,
  Plus,
  Search,
  Settings,
  Trash2,
  X,
} from 'lucide-react';
import BrandLogo from './BrandLogo';

function groupConversations(items) {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const dayMs = 24 * 60 * 60 * 1000;

  const pinned = [];
  const today = [];
  const yesterday = [];
  const last7 = [];
  const older = [];

  const sorted = [...items].sort(
    (a, b) => new Date(b.updatedAt || b.createdAt) - new Date(a.updatedAt || a.createdAt)
  );

  for (const conv of sorted) {
    if (conv.pinned) {
      pinned.push(conv);
      continue;
    }
    const ts = new Date(conv.updatedAt || conv.createdAt).getTime();
    if (ts >= startOfToday) {
      today.push(conv);
    } else if (ts >= startOfToday - dayMs) {
      yesterday.push(conv);
    } else if (ts >= startOfToday - 7 * dayMs) {
      last7.push(conv);
    } else {
      older.push(conv);
    }
  }

  return [
    { label: 'Pinned', items: pinned },
    { label: 'Today', items: today },
    { label: 'Yesterday', items: yesterday },
    { label: 'Previous 7 Days', items: last7 },
    { label: 'Older', items: older },
  ].filter((g) => g.items.length > 0);
}

export default function Sidebar({
  conversations,
  activeId,
  onSelectConversation,
  onNewConversation,
  onRenameConversation,
  onTogglePinConversation,
  onDeleteConversation,
  onOpenSettings,
  onOpenHelp,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  const [searchQuery, setSearchQuery] = useState('');
  const [openMenuId, setOpenMenuId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editValue, setEditValue] = useState('');
  const menuRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setOpenMenuId(null);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        c.messages.some((m) => m.content.toLowerCase().includes(q))
    );
  }, [conversations, searchQuery]);

  const groups = useMemo(() => groupConversations(filtered), [filtered]);

  const beginRename = (conv) => {
    setOpenMenuId(null);
    setEditingId(conv.id);
    setEditValue(conv.title);
  };

  const commitRename = (id) => {
    const trimmed = editValue.trim();
    if (trimmed) onRenameConversation(id, trimmed);
    setEditingId(null);
  };

  const renderExpanded = (isMobile = false) => (
    <div className="flex h-full flex-col bg-sidebar border-r border-line select-none">
      {/* Top logo & collapse */}
      <div className="flex items-center justify-between px-4 py-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <BrandLogo size="sm" />
          <span className="text-[15.5px] font-semibold tracking-tight text-ink truncate">
            EduAssist AI
          </span>
        </div>
        {isMobile ? (
          <button
            type="button"
            onClick={onCloseMobile}
            className="flex h-8 w-8 items-center justify-center rounded-[10px] text-muted hover:bg-primary-selected hover:text-primary-deep transition-colors"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            className="flex h-8 w-8 items-center justify-center rounded-[10px] text-muted hover:bg-primary-selected hover:text-primary-deep transition-colors"
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* New Chat + Search */}
      <div className="px-3.5 space-y-2.5 pb-3">
        <button
          type="button"
          onClick={() => {
            onNewConversation();
            if (isMobile) onCloseMobile();
          }}
          className="flex w-full items-center justify-center gap-2 rounded-[12px] bg-primary px-3.5 py-2.5 text-[13.5px] font-medium text-white shadow-card hover:bg-primary-hover transition-colors"
        >
          <Plus className="h-4 w-4" strokeWidth={2.2} />
          New Chat
        </button>

        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search chats..."
            aria-label="Search chats"
            className="w-full rounded-[12px] border border-line bg-surface py-2 pl-8.5 pr-8 text-[13px] text-ink placeholder:text-muted/80 focus:border-primary/50 focus:outline-none focus:ring-2 focus:ring-primary/10 transition-colors"
            style={{ paddingLeft: '2.1rem' }}
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-primary-deep"
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Grouped conversation history */}
      <div className="flex-1 overflow-y-auto px-3 pb-3 space-y-4">
        {groups.length === 0 ? (
          <p className="px-2 py-6 text-center text-[12.5px] text-muted">
            No matching conversations.
          </p>
        ) : (
          groups.map((group) => (
            <section key={group.label}>
              <h2 className="px-2.5 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted/80">
                {group.label}
              </h2>
              <div className="space-y-0.5">
                {group.items.map((conv) => {
                  const isActive = conv.id === activeId;
                  const isMenuOpen = openMenuId === conv.id;
                  const isEditing = editingId === conv.id;

                  return (
                    <div
                      key={conv.id}
                      className={`group relative flex items-center rounded-[11px] transition-colors ${
                        isActive
                          ? 'bg-primary-selected text-primary-deep font-medium'
                          : 'text-ink/85 hover:bg-primary-light'
                      }`}
                    >
                      {isEditing ? (
                        <input
                          type="text"
                          autoFocus
                          value={editValue}
                          onChange={(e) => setEditValue(e.target.value)}
                          onBlur={() => commitRename(conv.id)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') commitRename(conv.id);
                            if (e.key === 'Escape') setEditingId(null);
                          }}
                          className="w-full rounded-[10px] border border-primary bg-surface px-2.5 py-2 text-[13px] text-ink focus:outline-none"
                        />
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              onSelectConversation(conv.id);
                              if (isMobile) onCloseMobile();
                            }}
                            className="flex min-w-0 flex-1 items-center gap-2 px-2.5 py-2 text-left text-[13px]"
                          >
                            {conv.pinned && (
                              <Pin className="h-3 w-3 shrink-0 text-primary" />
                            )}
                            <span className="truncate">{conv.title}</span>
                          </button>

                          <div
                            className="relative pr-1.5"
                            ref={isMenuOpen ? menuRef : null}
                          >
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setOpenMenuId(isMenuOpen ? null : conv.id);
                              }}
                              className={`flex h-7 w-7 items-center justify-center rounded-[8px] text-muted hover:bg-surface hover:text-primary-deep transition-all ${
                                isMenuOpen || isActive
                                  ? 'opacity-100'
                                  : 'opacity-0 group-hover:opacity-100 focus:opacity-100'
                              }`}
                              aria-label="Conversation options"
                            >
                              <MoreHorizontal className="h-4 w-4" />
                            </button>

                            {isMenuOpen && (
                              <div className="absolute right-0 top-8 z-30 w-40 rounded-[12px] border border-line bg-surface p-1 shadow-soft">
                                <button
                                  type="button"
                                  onClick={() => beginRename(conv)}
                                  className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-1.5 text-[12.5px] text-ink hover:bg-primary-light hover:text-primary-deep"
                                >
                                  <Pencil className="h-3.5 w-3.5" />
                                  Rename
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    onTogglePinConversation(conv.id);
                                    setOpenMenuId(null);
                                  }}
                                  className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-1.5 text-[12.5px] text-ink hover:bg-primary-light hover:text-primary-deep"
                                >
                                  {conv.pinned ? (
                                    <>
                                      <PinOff className="h-3.5 w-3.5" />
                                      Unpin
                                    </>
                                  ) : (
                                    <>
                                      <Pin className="h-3.5 w-3.5" />
                                      Pin chat
                                    </>
                                  )}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    onDeleteConversation(conv.id);
                                    setOpenMenuId(null);
                                  }}
                                  className="flex w-full items-center gap-2 rounded-[8px] px-2.5 py-1.5 text-[12.5px] text-ink hover:bg-primary-light hover:text-primary-deep"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                  Delete
                                </button>
                              </div>
                            )}
                          </div>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          ))
        )}
      </div>

      {/* Bottom section */}
      <div className="border-t border-line px-3 py-3 space-y-0.5 safe-bottom">
        <button
          type="button"
          onClick={() => {
            onOpenSettings();
            if (isMobile) onCloseMobile();
          }}
          className="flex w-full items-center gap-2.5 rounded-[11px] px-2.5 py-2 text-[13px] font-medium text-ink/85 hover:bg-primary-light hover:text-primary-deep transition-colors"
        >
          <Settings className="h-4 w-4 text-primary" />
          Settings
        </button>
        <button
          type="button"
          onClick={() => {
            onOpenHelp();
            if (isMobile) onCloseMobile();
          }}
          className="flex w-full items-center gap-2.5 rounded-[11px] px-2.5 py-2 text-[13px] font-medium text-ink/85 hover:bg-primary-light hover:text-primary-deep transition-colors"
        >
          <HelpCircle className="h-4 w-4 text-primary" />
          Help &amp; Support
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop sidebar (expanded or compact rail) */}
      {collapsed ? (
        <aside className="hidden lg:flex w-[64px] shrink-0 h-full flex-col items-center justify-between border-r border-line bg-sidebar py-4">
          <div className="flex flex-col items-center gap-3">
            <button
              type="button"
              onClick={onToggleCollapse}
              className="flex h-9 w-9 items-center justify-center rounded-[11px] text-muted hover:bg-primary-selected hover:text-primary-deep transition-colors"
              aria-label="Expand sidebar"
              title="Expand sidebar"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onNewConversation}
              className="flex h-9 w-9 items-center justify-center rounded-[11px] bg-primary text-white shadow-card hover:bg-primary-hover transition-colors"
              aria-label="New chat"
              title="New Chat"
            >
              <Plus className="h-4 w-4" />
            </button>
          </div>
          <div className="flex flex-col items-center gap-2">
            <button
              type="button"
              onClick={onOpenSettings}
              className="flex h-9 w-9 items-center justify-center rounded-[11px] text-primary hover:bg-primary-selected transition-colors"
              aria-label="Settings"
              title="Settings"
            >
              <Settings className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onOpenHelp}
              className="flex h-9 w-9 items-center justify-center rounded-[11px] text-primary hover:bg-primary-selected transition-colors"
              aria-label="Help & Support"
              title="Help & Support"
            >
              <HelpCircle className="h-4 w-4" />
            </button>
          </div>
        </aside>
      ) : (
        <aside className="hidden lg:block w-[272px] shrink-0 h-full">
          {renderExpanded(false)}
        </aside>
      )}

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-ink/20 backdrop-blur-[1px]"
            onClick={onCloseMobile}
          />
          <aside className="relative z-50 w-[286px] max-w-[85vw] h-full shadow-soft">
            {renderExpanded(true)}
          </aside>
        </div>
      )}
    </>
  );
}
