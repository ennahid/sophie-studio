<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<?php while (have_posts()) : the_post(); ?>
<div class="wrap section layout-sidebar">
  <article <?php post_class('post-article'); ?>>
    <header class="entry-header">
      <?php sophie_breadcrumbs(); ?>
      <?php sophie_kicker(); ?>
      <h1 class="entry-title"><?php the_title(); ?></h1>
      <p class="entry-meta">
        <span>By <?php the_author(); ?></span>
        <span aria-hidden="true">·</span>
        <time datetime="<?php echo esc_attr(get_the_modified_date('c')); ?>"><?php echo esc_html(get_the_modified_date() !== get_the_date() ? 'Updated ' . get_the_modified_date() : get_the_date()); ?></time>
        <span aria-hidden="true">·</span>
        <span><?php echo (int) sophie_reading_time(); ?> min read</span>
      </p>
    </header>
    <?php if (has_post_thumbnail()) : ?>
      <figure class="entry-hero">
        <?php the_post_thumbnail('large', ['sizes' => '(max-width: 760px) 100vw, 720px', 'loading' => 'eager', 'fetchpriority' => 'high', 'data-pin-description' => get_the_title()]); ?>
        <?php if ($cap = get_the_post_thumbnail_caption()) : ?><figcaption><?php echo esc_html($cap); ?></figcaption><?php endif; ?>
      </figure>
    <?php endif; ?>
    <div class="entry-content">
      <?php the_content(); ?>
    </div>
    <footer class="entry-footer">
      <?php if ($tags = get_the_tag_list('<ul class="pill-list"><li>', '</li><li>', '</li></ul>')) { echo wp_kses_post($tags); } ?>
      <?php sophie_share_links(); ?>
      <div class="author-box">
        <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/logo-round.jpg'); ?>" width="88" height="88" alt="" loading="lazy" data-pin-nopin="true">
        <div>
          <p class="author-name"><?php the_author(); ?></p>
          <p>We round up cozy home decor, seasonal styling and gift ideas for real homes and real budgets. Save your favorites to Pinterest so you can find them again.</p>
        </div>
      </div>
    </footer>
  </article>
  <?php get_sidebar(); ?>
</div>
<?php $related = sophie_related_posts(get_the_ID());
if ($related) : ?>
<section class="wrap section related">
  <h2 class="section-title"><span>You might also love</span></h2>
  <div class="grid grid-3">
    <?php global $post; foreach ($related as $post) : setup_postdata($post); get_template_part('template-parts/card'); endforeach; wp_reset_postdata(); ?>
  </div>
</section>
<?php endif; ?>
<?php endwhile; ?>
<?php get_footer();
