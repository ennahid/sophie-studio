<?php if (!defined('ABSPATH')) { exit; } ?>
<aside class="sidebar" aria-label="Sidebar">
  <?php if (is_active_sidebar('sidebar-post')) : dynamic_sidebar('sidebar-post'); else : ?>
    <section class="widget widget-about">
      <img class="about-logo" src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/logo-round.jpg'); ?>" width="140" height="140" alt="" loading="lazy" data-pin-nopin="true">
      <h2 class="widget-title">Hello, and welcome</h2>
      <p>Sophie Studio is a little corner of the internet for cozy home decor, seasonal styling and gift ideas people actually want.</p>
      <?php if ($about = sophie_page_by_slug('about')) : ?><a class="text-link" href="<?php echo esc_url(get_permalink($about)); ?>">More about us</a><?php endif; ?>
    </section>
    <?php
    $recent = get_posts(['posts_per_page' => 4, 'post__not_in' => [get_the_ID()], 'ignore_sticky_posts' => true]);
    if ($recent) : ?>
    <section class="widget widget-recent">
      <h2 class="widget-title">Fresh ideas</h2>
      <ul class="mini-list">
        <?php foreach ($recent as $p) : ?>
        <li><a href="<?php echo esc_url(get_permalink($p)); ?>">
          <?php if (has_post_thumbnail($p)) { echo get_the_post_thumbnail($p, 'thumbnail', ['loading' => 'lazy', 'data-pin-nopin' => 'true', 'alt' => '']); } else { echo '<span class="mini-ph"></span>'; } ?>
          <span><?php echo esc_html(get_the_title($p)); ?></span></a></li>
        <?php endforeach; ?>
      </ul>
    </section>
    <?php endif; ?>
    <section class="widget widget-cats">
      <h2 class="widget-title">Browse</h2>
      <ul class="pill-list">
        <?php foreach (get_categories(['hide_empty' => true]) as $c) { if ($c->slug === 'uncategorized') { continue; } printf('<li><a href="%s">%s</a></li>', esc_url(get_category_link($c)), esc_html($c->name)); } ?>
      </ul>
    </section>
  <?php endif; ?>
</aside>
