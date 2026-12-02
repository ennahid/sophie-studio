<?php
/** Home: newest posts up top, category circles, latest grid, then a row per category. */
if (!defined('ABSPATH')) { exit; }
if (is_paged() || get_option('show_on_front') === 'page') {
    // A static front page set in Settings > Reading, or /page/2 of the post list.
    get_template_part(get_option('show_on_front') === 'page' && !is_paged() ? 'page' : 'index');
    return;
}
get_header();
$shown = [];
$featured = new WP_Query(['posts_per_page' => 3, 'no_found_rows' => true]);
?>
<section class="wrap intro">
  <p class="intro-line"><?php echo esc_html(get_bloginfo('description') ?: 'Warm homes, thoughtful gifts, and seasonal decor'); ?></p>
</section>

<?php if ($featured->have_posts()) : ?>
<section class="wrap featured" aria-label="Featured">
  <?php $i = 0; while ($featured->have_posts()) : $featured->the_post(); $shown[] = get_the_ID();
    get_template_part('template-parts/card', null, $i === 0
      ? ['size' => 'sophie-hero', 'eager' => true, 'sizes' => '(max-width: 900px) 100vw, 760px', 'excerpt' => true]
      : ['eager' => true, 'sizes' => '(max-width: 900px) 100vw, 380px']);
    $i++;
  endwhile; wp_reset_postdata(); ?>
</section>
<?php else : ?>
<section class="wrap section narrow center empty">
  <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/bow.png'); ?>" width="120" height="97" alt="" data-pin-nopin="true">
  <h1 class="page-title">New ideas are on the way</h1>
  <p>Cozy home decor, seasonal styling and gift guides, coming very soon.</p>
</section>
<?php endif; ?>

<?php
$order = ['home-decor', 'seasonal-decor', 'gift-guides', 'entertaining', 'printables'];
$cats = array_values(array_filter(array_map(fn($s) => get_category_by_slug($s), $order), fn($c) => $c && $c->count > 0));
if (count($cats) >= 2) : ?>
<section class="wrap section cat-circles" aria-label="Browse by topic">
  <?php foreach ($cats as $c) :
    $p = get_posts(['posts_per_page' => 1, 'cat' => $c->term_id, 'meta_key' => '_thumbnail_id', 'no_found_rows' => true]); ?>
    <a class="cat-circle" href="<?php echo esc_url(get_category_link($c)); ?>">
      <span class="cat-img"><?php echo $p ? get_the_post_thumbnail($p[0], 'thumbnail', ['loading' => 'lazy', 'alt' => '', 'data-pin-nopin' => 'true']) : ''; ?></span>
      <span class="cat-name"><?php echo esc_html($c->name); ?></span>
    </a>
  <?php endforeach; ?>
</section>
<?php endif; ?>

<?php $latest = new WP_Query(['posts_per_page' => 6, 'post__not_in' => $shown, 'ignore_sticky_posts' => true, 'no_found_rows' => true]);
if ($latest->have_posts()) : ?>
<section class="wrap section">
  <h2 class="section-title"><span>Latest ideas</span></h2>
  <div class="grid grid-3">
    <?php while ($latest->have_posts()) : $latest->the_post(); $shown[] = get_the_ID(); get_template_part('template-parts/card'); endwhile; wp_reset_postdata(); ?>
  </div>
</section>
<?php endif; ?>

<?php foreach ($cats as $c) :
  $q = new WP_Query(['posts_per_page' => 4, 'cat' => $c->term_id, 'post__not_in' => $shown, 'ignore_sticky_posts' => true, 'no_found_rows' => true]);
  if ($q->post_count < 4) { continue; } // a half-empty row looks unfinished; the category stays in the nav and circles ?>
<section class="wrap section">
  <div class="section-head">
    <h2 class="section-title"><span><?php echo esc_html($c->name); ?></span></h2>
    <a class="text-link" href="<?php echo esc_url(get_category_link($c)); ?>">See all</a>
  </div>
  <div class="grid grid-4">
    <?php while ($q->have_posts()) : $q->the_post(); $shown[] = get_the_ID(); get_template_part('template-parts/card'); endwhile; wp_reset_postdata(); ?>
  </div>
</section>
<?php endforeach; ?>

<section class="about-band">
  <div class="wrap about-inner">
    <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/logo-round.jpg'); ?>" width="180" height="180" alt="" loading="lazy" data-pin-nopin="true">
    <div>
      <p class="eyebrow">Hello, and welcome</p>
      <h2>Pretty, livable ideas for every season</h2>
      <p>We gather cozy home decor, seasonal styling and gift ideas for real homes and real budgets. Find something you love, then save it to Pinterest for later.</p>
      <?php if ($about = sophie_page_by_slug('about')) : ?><a class="btn" href="<?php echo esc_url(get_permalink($about)); ?>">About Sophie Studio</a><?php endif; ?>
    </div>
  </div>
</section>
<?php get_footer();
