<?php
/**
 * Plugin Name: Sophie Pin Board
 * Description: A kanban board (To create, Ready, Posted) of Pinterest pins for published posts. Each card has the
 *              pin title, description, link, board, and an image prompt to paste into ChatGPT or another image tool.
 *              Pin ideas come from the pipeline (post meta "sophie_pins"); posts without them get one basic card.
 */

if (!defined('ABSPATH')) { exit; }

const SOPHIE_PIN_STATUSES = ['todo' => 'To create', 'ready' => 'Ready', 'posted' => 'Posted'];

add_action('init', function () {
    foreach (['sophie_pins', 'sophie_pin_status'] as $key) {
        register_post_meta('post', $key, [
            'type' => 'string', 'single' => true, 'show_in_rest' => true,
            'auth_callback' => function () { return current_user_can('edit_posts'); },
        ]);
    }
});

/** All pin cards for published posts, newest posts first. */
function sophie_pin_cards(): array {
    $posts = get_posts([
        'post_type' => 'post', 'post_status' => 'publish', 'numberposts' => 300,
        'orderby' => 'date', 'order' => 'DESC',
    ]);
    $cards = [];
    foreach ($posts as $post) {
        $data   = json_decode((string) get_post_meta($post->ID, 'sophie_pins', true), true) ?: [];
        $status = json_decode((string) get_post_meta($post->ID, 'sophie_pin_status', true), true) ?: [];
        $pins   = $data['pins'] ?? [];
        if (!$pins) {
            $title = wp_strip_all_tags(get_the_title($post));
            $pins = [[
                'overlay_text' => $title,
                'title'        => mb_substr($title, 0, 100),
                'description'  => mb_substr(wp_strip_all_tags(get_the_excerpt($post)), 0, 450),
                'image_prompt' => "Vertical 2:3 photo-realistic styled scene for a home decor and gifts blog post titled \"$title\". "
                                . 'Natural light, warm palette, calm empty area in the top third for title text. '
                                . 'No text, letters, logos, brand names or recognizable people.',
            ]];
        }
        foreach (array_values($pins) as $i => $pin) {
            $cards[] = [
                'post_id'   => $post->ID,
                'idx'       => $i,
                'status'    => $status[$i] ?? 'todo',
                'post'      => wp_strip_all_tags(get_the_title($post)),
                'edit'      => get_edit_post_link($post->ID, 'raw'),
                'link'      => get_permalink($post),
                'board'     => $data['board'] ?? '',
                'keyword'   => $data['keyword'] ?? '',
                'overlay'   => $pin['overlay_text'] ?? '',
                'title'     => $pin['title'] ?? '',
                'desc'      => $pin['description'] ?? '',
                'prompt'    => $pin['image_prompt'] ?? '',
                'published' => get_the_date('M j', $post),
            ];
        }
    }
    return $cards;
}

add_action('admin_menu', function () {
    add_menu_page('Pin Board', 'Pin Board', 'edit_others_posts', 'sophie-pins', 'sophie_pin_board_page', 'dashicons-pinterest', 4);
});

add_action('wp_ajax_sophie_pin_move', function () {
    check_ajax_referer('sophie_pin_move');
    $post_id = (int) ($_POST['post_id'] ?? 0);
    $idx     = (int) ($_POST['idx'] ?? -1);
    $to      = sanitize_key($_POST['status'] ?? '');
    if (!$post_id || $idx < 0 || !isset(SOPHIE_PIN_STATUSES[$to]) || !current_user_can('edit_post', $post_id) || !current_user_can('edit_others_posts')) {
        wp_send_json_error('not allowed', 403);
    }
    $status = json_decode((string) get_post_meta($post_id, 'sophie_pin_status', true), true) ?: [];
    $status[$idx] = $to;
    update_post_meta($post_id, 'sophie_pin_status', wp_slash(wp_json_encode($status)));
    wp_send_json_success();
});

function sophie_pin_board_page() {
    $cards = sophie_pin_cards();
    $nonce = wp_create_nonce('sophie_pin_move');
    $counts = array_count_values(array_column($cards, 'status'));
    ?>
    <div class="wrap sophie-board-wrap">
      <h1>Pin Board</h1>
      <p class="description">Pins for your published posts. Copy the image prompt into ChatGPT, put the picture in your pin template with the
        overlay text, then post it on Pinterest with the title, description and link. Move each card along as you go.</p>
      <p><input type="search" id="sophie-filter" placeholder="Filter by post or board…" class="regular-text"></p>
      <div class="sophie-board">
        <?php foreach (SOPHIE_PIN_STATUSES as $key => $label): ?>
          <section class="sophie-col" data-status="<?php echo esc_attr($key); ?>">
            <h2><?php echo esc_html($label); ?> <span class="count"><?php echo (int) ($counts[$key] ?? 0); ?></span></h2>
            <div class="sophie-cards">
            <?php foreach ($cards as $c): if ($c['status'] !== $key) { continue; } ?>
              <article class="sophie-card" data-post="<?php echo (int) $c['post_id']; ?>" data-idx="<?php echo (int) $c['idx']; ?>"
                       data-search="<?php echo esc_attr(strtolower($c['post'] . ' ' . $c['board'])); ?>">
                <div class="meta"><a href="<?php echo esc_url($c['edit']); ?>"><?php echo esc_html($c['post']); ?></a> · pin <?php echo (int) $c['idx'] + 1; ?> · <?php echo esc_html($c['published']); ?></div>
                <div class="overlay"><?php echo esc_html($c['overlay']); ?></div>
                <?php
                $fields = [
                    'Pin title'    => $c['title'],
                    'Description'  => $c['desc'],
                    'Link'         => $c['link'],
                    'Board'        => $c['board'],
                    'Image prompt' => $c['prompt'],
                ];
                foreach ($fields as $name => $val): if ($val === '') { continue; } ?>
                  <div class="field">
                    <div class="label"><?php echo esc_html($name); ?> <button type="button" class="button-link copy" data-text="<?php echo esc_attr($val); ?>">Copy</button></div>
                    <div class="val<?php echo $name === 'Image prompt' ? ' prompt' : ''; ?>"><?php echo esc_html($val); ?></div>
                  </div>
                <?php endforeach; ?>
                <div class="moves">
                  <button type="button" class="button move" data-dir="-1">◀</button>
                  <button type="button" class="button button-primary move" data-dir="1">▶</button>
                </div>
              </article>
            <?php endforeach; ?>
            </div>
          </section>
        <?php endforeach; ?>
      </div>
    </div>
    <style>
      .sophie-board{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:start}
      @media (max-width:960px){.sophie-board{grid-template-columns:1fr}}
      .sophie-col{background:#f0ece6;border-radius:10px;padding:10px 10px 4px}
      .sophie-col h2{margin:4px 6px 10px;font-size:15px}
      .sophie-col h2 .count{color:#6b5e52;font-weight:400}
      .sophie-card{background:#fff;border:1px solid #e2dbd1;border-radius:8px;padding:12px;margin-bottom:10px}
      .sophie-card .meta{font-size:12px;color:#6b5e52;margin-bottom:6px}
      .sophie-card .overlay{font-family:Georgia,serif;font-size:17px;font-weight:600;margin-bottom:8px}
      .sophie-card .field{margin:6px 0}
      .sophie-card .label{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:#8a7d70;display:flex;justify-content:space-between}
      .sophie-card .val{font-size:13px;white-space:pre-wrap;word-break:break-word}
      .sophie-card .val.prompt{background:#faf6f0;border-radius:6px;padding:6px 8px}
      .sophie-card .moves{display:flex;justify-content:space-between;margin-top:8px}
      .sophie-col[data-status="todo"] .move[data-dir="-1"],.sophie-col[data-status="posted"] .move[data-dir="1"]{visibility:hidden}
      .sophie-card .copy.done{color:#1a7f37}
    </style>
    <script>
    (function(){
      const order = <?php echo wp_json_encode(array_keys(SOPHIE_PIN_STATUSES)); ?>;
      const nonce = <?php echo wp_json_encode($nonce); ?>;
      const board = document.querySelector('.sophie-board');
      function recount(){ board.querySelectorAll('.sophie-col').forEach(c => c.querySelector('.count').textContent = c.querySelectorAll('.sophie-card').length); }
      board.addEventListener('click', async (e) => {
        const copy = e.target.closest('.copy');
        if (copy) {
          try { await navigator.clipboard.writeText(copy.dataset.text); } catch (_) {
            const t = document.createElement('textarea'); t.value = copy.dataset.text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove();
          }
          copy.textContent = 'Copied'; copy.classList.add('done');
          setTimeout(() => { copy.textContent = 'Copy'; copy.classList.remove('done'); }, 1500);
          return;
        }
        const move = e.target.closest('.move');
        if (!move) return;
        const card = move.closest('.sophie-card');
        const from = card.closest('.sophie-col').dataset.status;
        const to = order[order.indexOf(from) + Number(move.dataset.dir)];
        if (!to) return;
        const body = new URLSearchParams({action:'sophie_pin_move', _ajax_nonce:nonce, post_id:card.dataset.post, idx:card.dataset.idx, status:to});
        move.disabled = true;
        const r = await fetch(ajaxurl, {method:'POST', body, credentials:'same-origin'});
        move.disabled = false;
        if (!r.ok) { alert('Could not move this card. Reload and try again.'); return; }
        board.querySelector(`.sophie-col[data-status="${to}"] .sophie-cards`).prepend(card);
        recount();
      });
      document.getElementById('sophie-filter').addEventListener('input', (e) => {
        const q = e.target.value.toLowerCase();
        board.querySelectorAll('.sophie-card').forEach(c => c.style.display = c.dataset.search.includes(q) ? '' : 'none');
      });
    })();
    </script>
    <?php
}
