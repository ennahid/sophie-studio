<?php
/**
 * Sophie Studio theme: a light, ad-friendly decor blog theme built around the bow logo.
 * No page builder and no theme options: everything lives in this folder (mounted read-only from the repo).
 */

if (!defined('ABSPATH')) { exit; }

define('SOPHIE_THEME_URI', get_template_directory_uri());
define('SOPHIE_THEME_DIR', get_template_directory());

add_action('after_setup_theme', function () {
    add_theme_support('title-tag');
    add_theme_support('post-thumbnails');
    add_theme_support('automatic-feed-links');
    add_theme_support('responsive-embeds');
    add_theme_support('align-wide');
    add_theme_support('custom-logo', ['height' => 300, 'width' => 400, 'flex-width' => true, 'flex-height' => true]);
    add_theme_support('html5', ['search-form', 'gallery', 'caption', 'style', 'script', 'navigation-widgets']);
    add_theme_support('editor-styles');
    add_editor_style('assets/editor.css');

    // Featured images are 3:2 (see pipeline/sophie/ai_images.py), so cards crop lightly to 4:3.
    add_image_size('sophie-card', 640, 480, true);
    add_image_size('sophie-hero', 1200, 800, true);

    register_nav_menus([
        'primary' => 'Main menu (under the logo)',
        'footer'  => 'Footer links',
    ]);
});

$GLOBALS['content_width'] = 720;

add_action('widgets_init', function () {
    register_sidebar([
        'name'          => 'Post sidebar',
        'id'            => 'sidebar-post',
        'description'   => 'Shown next to posts on wide screens. Leave room at the bottom: Journey/Mediavine adds a sticky ad there.',
        'before_widget' => '<section id="%1$s" class="widget %2$s">',
        'after_widget'  => '</section>',
        'before_title'  => '<h2 class="widget-title">',
        'after_title'   => '</h2>',
    ]);
});

add_action('wp_enqueue_scripts', function () {
    $ver = (string) filemtime(SOPHIE_THEME_DIR . '/style.css');
    wp_enqueue_style('sophie', get_stylesheet_uri(), [], $ver);
    wp_enqueue_script('sophie', SOPHIE_THEME_URI . '/assets/site.js', [], (string) filemtime(SOPHIE_THEME_DIR . '/assets/site.js'), ['strategy' => 'defer', 'in_footer' => true]);
    // Block library styles are only needed for the few core blocks the pipeline writes.
    wp_dequeue_style('classic-theme-styles');
});

/** Preload the two fonts used above the fold, and the favicon when no Site Icon is set. */
add_action('wp_head', function () {
    foreach (['nunito-sans-latin-wght-normal.woff2', 'lora-latin-wght-normal.woff2'] as $f) {
        printf('<link rel="preload" href="%s" as="font" type="font/woff2" crossorigin>' . "\n", esc_url(SOPHIE_THEME_URI . '/assets/fonts/' . $f));
    }
    if (!has_site_icon()) {
        printf('<link rel="icon" href="%s" sizes="64x64">' . "\n", esc_url(SOPHIE_THEME_URI . '/assets/img/favicon.png'));
        printf('<link rel="apple-touch-icon" href="%s">' . "\n", esc_url(SOPHIE_THEME_URI . '/assets/img/apple-touch-icon.png'));
    }
    echo '<meta name="theme-color" content="#fbf7f4">' . "\n";
}, 2);

// Emoji scripts add a request on every page for nothing.
remove_action('wp_head', 'print_emoji_detection_script', 7);
remove_action('wp_print_styles', 'print_emoji_styles');

add_filter('excerpt_length', fn() => 22);
add_filter('excerpt_more', fn() => '…');

/** The post's main category: Rank Math's primary category if set, else the first one. */
function sophie_primary_category(?int $post_id = null): ?WP_Term {
    $post_id = $post_id ?: get_the_ID();
    $primary = (int) get_post_meta($post_id, 'rank_math_primary_category', true);
    if ($primary && ($term = get_term($primary, 'category')) && !is_wp_error($term)) {
        return $term;
    }
    $cats = get_the_category($post_id);
    return $cats ? $cats[0] : null;
}

function sophie_reading_time(?int $post_id = null): int {
    $words = str_word_count(wp_strip_all_tags(get_post_field('post_content', $post_id ?: get_the_ID())));
    return max(1, (int) round($words / 230));
}

/** Category link shown above titles. */
function sophie_kicker(?int $post_id = null): void {
    $cat = sophie_primary_category($post_id);
    if ($cat) {
        printf('<a class="kicker" href="%s">%s</a>', esc_url(get_category_link($cat)), esc_html($cat->name));
    }
}

/** Card image, or a soft branded placeholder when a post has no featured image. */
function sophie_card_image(string $size = 'sophie-card', string $sizes = '(max-width: 600px) 100vw, 400px', bool $eager = false): void {
    if (has_post_thumbnail()) {
        the_post_thumbnail($size, [
            'sizes'         => $sizes,
            'loading'       => $eager ? 'eager' : 'lazy',
            'fetchpriority' => $eager ? 'high' : 'auto',
            'alt'           => get_the_title(),
        ]);
    } else {
        printf('<span class="card-placeholder"><img src="%s" alt="" width="120" height="97" loading="lazy" data-pin-nopin="true"></span>', esc_url(SOPHIE_THEME_URI . '/assets/img/bow.png'));
    }
}

/** Main menu fallback: categories that have posts, then About. */
function sophie_menu_fallback(): void {
    $order = ['home-decor', 'seasonal-decor', 'gift-guides', 'entertaining', 'printables'];
    $cats = get_categories(['hide_empty' => true]);
    usort($cats, function ($a, $b) use ($order) {
        $ia = array_search($a->slug, $order, true); $ib = array_search($b->slug, $order, true);
        return ($ia === false ? 99 : $ia) <=> ($ib === false ? 99 : $ib);
    });
    echo '<ul class="menu">';
    printf('<li class="%s"><a href="%s">Home</a></li>', is_front_page() ? 'current-menu-item' : '', esc_url(home_url('/')));
    foreach ($cats as $c) {
        if ($c->slug === 'uncategorized') { continue; }
        $current = is_category($c->term_id) || (is_single() && has_category($c->term_id));
        printf('<li class="%s"><a href="%s">%s</a></li>', $current ? 'current-menu-item' : '', esc_url(get_category_link($c)), esc_html($c->name));
    }
    if ($about = sophie_page_by_slug('about')) {
        printf('<li class="%s"><a href="%s">About</a></li>', is_page($about->ID) ? 'current-menu-item' : '', esc_url(get_permalink($about)));
    }
    echo '</ul>';
}

/** Footer menu fallback: the published legal/info pages. */
function sophie_footer_fallback(): void {
    echo '<ul class="menu">';
    foreach (['about' => 'About', 'contact' => 'Contact', 'privacy-policy' => 'Privacy Policy', 'affiliate-disclosure' => 'Affiliate Disclosure'] as $slug => $label) {
        if ($p = sophie_page_by_slug($slug)) {
            printf('<li><a href="%s">%s</a></li>', esc_url(get_permalink($p)), esc_html($label));
        }
    }
    echo '</ul>';
}

/** A published page by slug, or by title (wp-init.sh creates "About", "Contact", ... by title). */
function sophie_page_by_slug(string $slug): ?WP_Post {
    if ($slug === 'privacy-policy' && ($pid = (int) get_option('wp_page_for_privacy_policy')) && get_post_status($pid) === 'publish') {
        return get_post($pid);
    }
    $found = get_posts(['post_type' => 'page', 'name' => $slug, 'post_status' => 'publish', 'posts_per_page' => 1]);
    if (!$found) {
        $title = ucwords(str_replace('-', ' ', $slug));
        $found = get_posts(['post_type' => 'page', 'title' => $title, 'post_status' => 'publish', 'posts_per_page' => 1]);
    }
    return $found ? $found[0] : null;
}

/**
 * WordPress drops its default widgets (Search, Recent Posts, Recent Comments) into the first sidebar when a
 * theme is activated, which would hide the theme's own sidebar. Start the post sidebar empty instead;
 * anything added later under Appearance > Widgets is kept.
 */
add_action('after_switch_theme', function () {
    $sidebars = get_option('sidebars_widgets', []);
    if (!empty($sidebars['sidebar-post'])) {
        $sidebars['wp_inactive_widgets'] = array_merge($sidebars['wp_inactive_widgets'] ?? [], $sidebars['sidebar-post']);
        $sidebars['sidebar-post'] = [];
        update_option('sidebars_widgets', $sidebars);
    }
}, 20);

/** Keep the Pinterest hover button off logos and small UI images. */
add_filter('get_custom_logo_image_attributes', function ($attr) { $attr['data-pin-nopin'] = 'true'; return $attr; });

/** Related posts: same main category first, then the latest. */
function sophie_related_posts(int $post_id, int $count = 3): array {
    $cat = sophie_primary_category($post_id);
    $args = ['posts_per_page' => $count, 'post__not_in' => [$post_id], 'ignore_sticky_posts' => true, 'no_found_rows' => true];
    $posts = $cat ? get_posts($args + ['cat' => $cat->term_id]) : [];
    if (count($posts) < $count) {
        $exclude = array_merge([$post_id], wp_list_pluck($posts, 'ID'));
        $posts = array_merge($posts, get_posts(['posts_per_page' => $count - count($posts), 'post__not_in' => $exclude] + $args));
    }
    return $posts;
}

function sophie_share_links(): void {
    $url = rawurlencode(get_permalink());
    $title = rawurlencode(get_the_title());
    $img = has_post_thumbnail() ? rawurlencode((string) get_the_post_thumbnail_url(null, 'full')) : '';
    $links = [
        'Pinterest' => "https://www.pinterest.com/pin/create/button/?url={$url}&media={$img}&description={$title}",
        'Facebook'  => "https://www.facebook.com/sharer/sharer.php?u={$url}",
        'Email'     => "mailto:?subject={$title}&body={$url}",
    ];
    echo '<div class="share"><span class="share-label">Share</span>';
    foreach ($links as $name => $href) {
        printf('<a class="share-%s" href="%s" target="_blank" rel="noopener nofollow">%s</a>', esc_attr(strtolower($name)), esc_url($href), esc_html($name));
    }
    echo '</div>';
}

/** Rank Math breadcrumbs when the plugin is active. */
function sophie_breadcrumbs(): void {
    if (function_exists('rank_math_the_breadcrumbs')) {
        rank_math_the_breadcrumbs();
    }
}

/** Numbered pagination for archives. */
function sophie_pagination(): void {
    the_posts_pagination(['mid_size' => 1, 'prev_text' => '← Newer', 'next_text' => 'Older →']);
}

/**
 * Excerpts: pipeline posts open with the affiliate disclosure, which makes a poor card excerpt.
 * Use the pipeline's meta description when there is one, else the text after the disclosure.
 */
add_filter('get_the_excerpt', function ($text, $post) {
    if ($text !== '' || !$post) { return $text; }
    $meta = trim((string) get_post_meta($post->ID, 'sophie_meta_description', true));
    if ($meta !== '') { return $meta; }
    $content = preg_replace('#<p[^>]*class="[^"]*sophie-disclosure[^"]*"[^>]*>.*?</p>#s', '', $post->post_content);
    $content = strip_shortcodes(excerpt_remove_blocks((string) $content));
    return wp_trim_words(wp_strip_all_tags($content), (int) apply_filters('excerpt_length', 22), '…');
}, 9, 2);


/**
 * Smaller photos: resized copies WordPress makes are saved as WebP (much smaller than JPEG at the same
 * quality); the uploaded original stays as it is. Existing photos get WebP copies after
 * `wp media regenerate --yes`. Responsive srcset for photos inside posts is handled in
 * mu-plugins/sophie-review-gate.php (pipeline side).
 */
add_filter('image_editor_output_format', function ($formats) {
    $formats['image/jpeg'] = 'image/webp';
    return $formats;
});
add_filter('wp_editor_set_quality', function ($quality, $mime) {
    return $mime === 'image/webp' ? 78 : $quality;
}, 10, 2);

/**
 * Once photos are converted to WebP (`wp media regenerate` with the filter above), the media library points at
 * photo.webp while posts written earlier still link photo.jpg. Point those links at the WebP file so the
 * srcset filter in mu-plugins/sophie-review-gate.php (priority 11) can find the image and serve phones a
 * small copy. Runs at priority 10, before it.
 */
add_filter('the_content', function ($content) {
    if (strpos($content, 'sophie-idea-photo') === false && strpos($content, 'sophie-product-photo') === false) {
        return $content;
    }
    return preg_replace_callback(
        '#(<figure class="sophie-(?:idea|product)-photo"[^>]*>(?:\s*<a [^>]*>)?\s*<img [^>]*?src=")([^"]+\.(?:jpe?g|png))(")#i',
        function ($m) {
            if (attachment_url_to_postid($m[2])) {
                return $m[0];
            }
            $webp = preg_replace('/\.(jpe?g|png)$/i', '.webp', $m[2]);
            return attachment_url_to_postid($webp) ? $m[1] . $webp . $m[3] : $m[0];
        },
        $content
    );
}, 10);
