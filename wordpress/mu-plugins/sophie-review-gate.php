<?php
/**
 * Plugin Name: Sophie Review Gate
 * Description: Blocks publishing a post until the human review is done. A post cannot go live while it
 *              still has [[...]] review markers, or if it has affiliate links but no disclosure box.
 *              Also stops the "pipeline" user from ever publishing on its own.
 */

if (!defined('ABSPATH')) { exit; }

/** Returns a list of reasons the content is not ready to publish (empty list = ready). */
function sophie_review_problems(string $content): array {
    $problems = [];
    if (preg_match_all('/\[\[(.{0,80}?)\]\]/s', $content, $m)) {
        $examples = array_slice(array_map('wp_strip_all_tags', $m[1]), 0, 3);
        $problems[] = sprintf(
            '%d review marker(s) still in the post, e.g. [[%s]]. Replace or delete every [[...]] marker.',
            count($m[0]),
            implode(']], [[', $examples)
        );
    }
    $has_affiliate = (bool) preg_match('/rel="[^"]*sponsored/i', $content);
    if ($has_affiliate && strpos($content, 'sophie-disclosure') === false) {
        $problems[] = 'The post has affiliate links but the disclosure box is missing. Put it back at the top.';
    }
    return $problems;
}

function sophie_is_going_live(string $status): bool {
    return in_array($status, ['publish', 'future'], true);
}

/** Block editor + REST API path: return a visible error instead of publishing. */
add_filter('rest_pre_insert_post', function ($prepared, $request) {
    $existing = !empty($prepared->ID) ? get_post($prepared->ID) : null;
    $status   = $prepared->post_status ?? ($existing ? $existing->post_status : 'draft');
    if (!sophie_is_going_live($status)) {
        return $prepared;
    }
    if (!current_user_can('publish_posts')) {
        return new WP_Error('sophie_review_gate', 'This account cannot publish. Save for review instead.', ['status' => 403]);
    }
    $content  = $prepared->post_content ?? ($existing ? $existing->post_content : '');
    $problems = sophie_review_problems((string) $content);
    if ($problems) {
        return new WP_Error('sophie_review_gate', 'Not published yet: ' . implode(' ', $problems), ['status' => 400]);
    }
    return $prepared;
}, 10, 2);

/** Classic editor, quick edit, cron and anything else: fall back to Pending Review. */
add_filter('wp_insert_post_data', function ($data, $postarr) {
    if (($data['post_type'] ?? '') !== 'post' || !sophie_is_going_live($data['post_status'] ?? '')) {
        return $data;
    }
    $problems = sophie_review_problems(wp_unslash($data['post_content'] ?? ''));
    if ($problems) {
        $data['post_status'] = 'pending';
        if ($uid = get_current_user_id()) {
            set_transient('sophie_gate_notice_' . $uid, $problems, 120);
        }
    }
    return $data;
}, 99, 2);

add_action('admin_notices', function () {
    $key = 'sophie_gate_notice_' . get_current_user_id();
    $problems = get_transient($key);
    if (!$problems) { return; }
    delete_transient($key);
    echo '<div class="notice notice-error"><p><strong>Not published, still in review:</strong></p><ul>';
    foreach ($problems as $p) { echo '<li>' . esc_html($p) . '</li>'; }
    echo '</ul></div>';
});

/** Highlight review markers in the editor so they're easy to spot. */
add_action('enqueue_block_editor_assets', function () {
    wp_add_inline_style('wp-edit-blocks', '.sophie-review{background:#fff3cd;border-left:4px solid #e0a800;padding:12px 16px;}');
});

/** Front-end styles for the boxes the pipeline inserts. */
add_action('wp_head', function () {
    echo '<style>
.sophie-disclosure{font-size:.9em;background:#f6f1ea;border-radius:8px;padding:12px 16px;margin:0 0 1.5em}
.sophie-product{border:1px solid #e8e0d5;border-radius:10px;padding:16px 18px;margin:1.2em 0}
.sophie-product h3{margin-top:0}
.sophie-product-photo{margin:0 0 12px}
.sophie-product-photo img{width:100%;height:auto;aspect-ratio:3/2;object-fit:cover;border-radius:8px;display:block}
.sophie-product-photo figcaption{font-size:.78em;color:#8a7d70;margin-top:4px}
.sophie-product .sophie-btn{display:inline-block;background:#b5543c;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;font-weight:600}
.sophie-product .sophie-price{color:#6b5e52;font-size:.9em;margin-left:.5em}
.sophie-top-picks,.sophie-editors-take{background:#f6f1ea;border-left:4px solid #b5543c;border-radius:8px;padding:14px 18px;margin:1.5em 0}
.sophie-top-picks h3,.sophie-editors-take h3{margin-top:0}
.sophie-product .sophie-skip{font-size:.92em;color:#6b5e52}
.sophie-compare table{font-size:.9em}
.sophie-compare th{background:#f6f1ea;text-align:left}
.sophie-idea-photo{margin:.6em 0 1em}
.sophie-idea-photo img{width:100%;max-width:480px;height:auto;aspect-ratio:2/3;object-fit:cover;border-radius:10px;display:block;margin:0 auto}
.sophie-idea-photo figcaption{font-size:.78em;color:#8a7d70;text-align:center;margin-top:4px}
.sophie-look{background:#f6f1ea;border-radius:8px;padding:10px 16px;margin:.8em 0 1.6em}
.sophie-look .sophie-look-h{font-weight:700;margin:0 0 4px;font-size:.95em}
.sophie-look ul{margin:0;padding-left:1.1em}
.sophie-look li{margin:.25em 0;font-size:.95em}
.sophie-look .sophie-store{color:#8a7d70;font-size:.85em}
</style>';
});

/** Pinterest "Save" button on hover over post images (data-pin-description sets the pin text). */
add_action('wp_footer', function () {
    if (!is_singular('post')) { return; }
    echo '<script async defer data-pin-hover="true" data-pin-tall="true" src="https://assets.pinterest.com/js/pinit.js"></script>';
});

/**
 * SEO fields from the pipeline. WordPress drops the slug of a Pending post saved by an account that
 * cannot publish, so the pipeline stores its slug, meta description and focus keyword as post meta.
 * On first publish we apply the slug (unless you changed it yourself) and copy the SEO fields into
 * Rank Math when those are still empty.
 */
add_action('init', function () {
    foreach (['sophie_slug', 'sophie_meta_description', 'sophie_focus_keyword'] as $key) {
        register_post_meta('post', $key, [
            'type' => 'string', 'single' => true, 'show_in_rest' => true,
            'auth_callback' => function () { return current_user_can('edit_posts'); },
        ]);
    }
});

add_filter('wp_insert_post_data', function ($data, $postarr) {
    $id = (int) ($postarr['ID'] ?? 0);
    if (!$id || ($data['post_type'] ?? '') !== 'post' || !sophie_is_going_live($data['post_status'] ?? '')) {
        return $data;
    }
    if (in_array(get_post_status($id), ['publish', 'future'], true)) {
        return $data;  // already live: never change its URL
    }
    $wanted = sanitize_title((string) get_post_meta($id, 'sophie_slug', true));
    $from_title = sanitize_title(wp_unslash($data['post_title'] ?? ''));
    $current = (string) ($data['post_name'] ?? '');
    if ($wanted && ($current === '' || strpos($current, $from_title) === 0)) {
        $data['post_name'] = wp_unique_post_slug($wanted, $id, $data['post_status'], 'post', (int) $data['post_parent']);
    }
    return $data;
}, 100, 2);

add_action('transition_post_status', function ($new, $old, $post) {
    if ($post->post_type !== 'post' || $new !== 'publish' || $old === 'publish') { return; }
    $map = ['sophie_meta_description' => 'rank_math_description', 'sophie_focus_keyword' => 'rank_math_focus_keyword'];
    foreach ($map as $from => $to) {
        $val = get_post_meta($post->ID, $from, true);
        if ($val && !get_post_meta($post->ID, $to, true)) {
            update_post_meta($post->ID, $to, $val);
        }
    }
}, 10, 3);


/**
 * Responsive photos: give pipeline photos (idea + product card) the wp-image-{id} class so WordPress adds
 * srcset/sizes and phones download a smaller file. New posts already have it; this covers older ones.
 */
add_filter('the_content', function ($content) {
    if (strpos($content, 'sophie-idea-photo') === false && strpos($content, 'sophie-product-photo') === false) {
        return $content;
    }
    return preg_replace_callback(
        '#(<figure class="sophie-(?:idea|product)-photo"[^>]*>(?:\s*<a [^>]*>)?\s*)<img (?![^>]*wp-image-)([^>]*?)src="([^"]+)"#',
        function ($m) {
            $id = attachment_url_to_postid($m[3]);
            return $id ? $m[1] . '<img class="wp-image-' . (int) $id . '" ' . $m[2] . 'src="' . $m[3] . '"' : $m[0];
        },
        $content
    );
}, 11);
