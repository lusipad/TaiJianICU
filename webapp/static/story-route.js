// Keep the downloaded manuscript immutable. All three readers rebuild this view on entry.
window.storyRoute = (() => {
  function rewind(tree, node, flags) {
    if (!tree?.nodes?.node_hl_interlude_81 || !node) return false;
    let changed = false;
    for (const flag of tree.fate_flags || []) {
      if (flag.source_chapter > node.chapter_number || flag.source_node_id === node.node_id) {
        if (flags.delete(flag.flag_id)) changed = true;
      }
    }
    return changed;
  }

  function chapter(node, flags) {
    const version = node.editions?.find(v => v.required_flags.every(id => flags.has(id)));
    if (version) {
      node = {
        ...node,
        ...version,
        choice_title: version.choice_title || node.choice_title,
        chapter_subtitle: version.title.split(" · ").slice(1).join(" · ") || version.title,
        media: { ...version.beats[0].media, music_url: node.media.music_url },
        butterfly_echoes: (node.butterfly_echoes || []).filter(e => e.passage),
        consequence_notices: version.choice_title ? [version.branch_label] : node.consequence_notices,
        ending: version.ending || node.ending,
      };
    }
    const passages = (node.butterfly_echoes || []).filter(e => e.passage && flags.has(e.flag_id));
    if (!passages.length) return node;
    const paragraphs = node.text.split(/\r?\n+/).map(line => line.trim()).filter(Boolean);
    paragraphs.splice(1, 0, ...passages.map(e => e.passage));
    return {
      ...node,
      manuscriptText: node.text,
      text: paragraphs.join("\n\n"),
      butterfly_echoes: node.butterfly_echoes.filter(e => !e.passage),
      beats: node.beats.map(b => ({
        ...b,
        start_paragraph: b.start_paragraph ? b.start_paragraph + passages.length : 0,
        end_paragraph: b.end_paragraph ? b.end_paragraph + passages.length : 0,
      })),
    };
  }

  function nodes(tree, flags) {
    const source = tree?.nodes || {};
    if (!tree?.fate_flags?.length) return source;
    const view = {};
    for (const [id, node] of Object.entries(source)) view[id] = chapter(node, flags);
    for (const [id, node] of Object.entries(view)) {
      if (!node.choices?.length) continue;
      const choices = node.choices.map(choice => {
        const target = view[choice.child_node_ids?.[0]];
        if (!target || !target.required_flags) return choice;
        const next = target.chapter_number > node.chapter_number;
        return {
          ...choice,
          title: next ? "续读 · " + target.title : target.choice_title || choice.title,
          tone_tag: target.branch_label,
          hook_excerpt: target.summary,
          emotional_direction: target.summary,
          preview_image_url: target.media.image_url,
          character_focus: target.beats[0].focus_characters,
          consequences: [target.branch_label],
        };
      });
      view[id] = { ...node, choices };
    }
    return view;
  }
  return { nodes, rewind };
})();
